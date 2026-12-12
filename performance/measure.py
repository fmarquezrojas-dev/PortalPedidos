"""Conciliación de los efectos de k6 y observación pasiva de SQL y del Outbox."""
from collections import defaultdict
from datetime import datetime, timezone
import json
import math
import re
from statistics import mean, median
import subprocess
import time

from lab import HERE, K6, command, require, samples


def stats(numbers):
    numbers = sorted(numbers)
    if not numbers:
        return {}
    result = {"count": len(numbers), "avg": mean(numbers), "med": median(numbers), "max": numbers[-1]}
    for n in (90, 95, 99):
        result[f"p{n}"] = numbers[math.ceil(len(numbers) * n / 100) - 1]
    return {key: round(value, 3) for key, value in result.items()}


def aggregate(records):
    groups = defaultdict(lambda: defaultdict(list))
    for record in records:
        for key, value in record.items():
            if key != "op" and value is not None:
                groups[record["op"]][key].append(value)
    return {op: {key: stats(values) for key, values in columns.items()} for op, columns in groups.items()}


def integrity(lab, before):
    return lab.sql(f"DECLARE @before bigint={before};\n" + (HERE / "data/integrity.sql").read_text())


def consistent(row):
    return row["messages"] == row["receipts"] and not any(row[key] for key in (
        "financialErrors", "mismatches", "stockErrors", "excessReservations",
        "duplicateReceipts", "duplicateMessages"))


def queue(lab, before):
    return lab.sql(f"""
        SELECT COUNT(*) messages, COUNT(CASE WHEN m.Status='Succeeded' THEN 1 END) done,
            COUNT(CASE WHEN m.Status='Unknown' THEN 1 END) uncertain,
            COUNT(CASE WHEN m.Status='DeadLetter' THEN 1 END) review,
            COUNT(CASE WHEN m.Status='Rejected' THEN 1 END) rejected,
            COUNT(CASE WHEN m.CompletedAtUtc IS NULL THEN 1 END) pending,
            COALESCE(MAX(IIF(m.CompletedAtUtc IS NULL,DATEDIFF(ms,m.CreatedAtUtc,SYSUTCDATETIME()),0)),0) oldestMs
        FROM OutboxMessages m JOIN SalesOrders o ON m.OrderId=o.Id WHERE o.PublicNumber>{before}
        FOR JSON PATH, WITHOUT_ARRAY_WRAPPER""")


def timings(lab, before):
    rows = lab.sql(f"""
        SELECT DATEDIFF(ms,m.CreatedAtUtc,MIN(a.StartedAtUtc)) claimMs,
            DATEDIFF(ms,m.CreatedAtUtc,m.CompletedAtUtc) totalMs,
            SUM(a.DurationMs) attemptMs, COUNT(*) attempts,
            DATEDIFF(ms,MIN(m.CreatedAtUtc) OVER (),m.CompletedAtUtc) sinceFirstMs,
            DATEDIFF(ms,MAX(m.CreatedAtUtc) OVER (),m.CompletedAtUtc) sinceLastMs
        FROM OutboxMessages m JOIN SalesOrders o ON m.OrderId=o.Id
        JOIN IntegrationAttempts a ON m.Id=a.MessageId
        WHERE o.PublicNumber>{before} AND m.Status='Succeeded'
        GROUP BY m.Id,m.CreatedAtUtc,m.CompletedAtUtc FOR JSON PATH""") or []
    if not rows:
        return {}
    elapsed = max(r["sinceFirstMs"] for r in rows)
    return dict(completed=len(rows), retries=sum(r["attempts"] - 1 for r in rows),
                elapsedMs=elapsed, afterLastMs=max(r["sinceLastMs"] for r in rows),
                perMinute=round(len(rows) * 60000 / max(1, elapsed), 2),
                **{key: stats(r[key] for r in rows) for key in ("claimMs", "totalMs", "attemptMs")})


def resource_sample(lab, elapsed):
    containers = [lab.container(s) for s in ("portal", "erp", "sql")]
    lines = command("docker", "stats", "--no-stream", "--format",
                    "{{.Name}} {{.CPUPerc}} {{.MemUsage}}", *containers, timeout=20)
    start = time.time()
    remote = float(command("docker", "exec", lab.container("sql"), "date", "+%s.%N"))
    end = time.time()
    row = {"seconds": round(elapsed, 2), "guestOffsetMs": round((remote - (start + end)/2) * 1000),
           "uncertaintyMs": round((end - start) * 500)}
    for line in lines.splitlines():
        name, cpu, used, _, limit = line.split()
        def mib(value):
            amount, unit = re.fullmatch(r"([\d.]+)(\w+)", value).groups()
            return float(amount) * {"B": 1/1048576, "KiB": 1/1024, "MiB": 1, "GiB": 1024}[unit]
        row[name.split("-")[-2]] = {"cpu": float(cpu.strip("%")), "MiB": round(mib(used), 1)}
        require(mib(used) < 0.93 * mib(limit), f"Memoria crítica en {name}")
    return row


def load(lab, settings, report):
    args = ["docker", "run", "--rm", "--name", lab.project + "-k6", "--network", lab.network,
            "--user", "1654:1654", "--read-only", "--cap-drop=ALL", "--memory", "768m",
            "-e", "SSL_CERT_FILE=/run/ca.crt", "-v", f"{HERE / 'k6'}:/perf:ro",
            "-v", f"{lab.private / 'ca.crt'}:/run/ca.crt:ro",
            "-v", f"{lab.private / 'seed-password'}:/run/seed-password:ro",
            K6, "run", "--quiet", "--no-usage-report"]
    for key, value in settings.items():
        args.extend(["-e", f"{key.upper()}={value}"])
    args.append("/perf/main.js")
    start = time.monotonic()
    report["resources"] = []
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          text=True, encoding="utf-8", errors="replace") as process:
        try:
            while True:
                try:
                    out, err = process.communicate(timeout=1 if not report["resources"] else 4)
                    break
                except subprocess.TimeoutExpired:
                    elapsed = time.monotonic() - start
                    require(elapsed < settings["seconds"] + 90, "Tiempo máximo k6")
                    report["resources"].append(resource_sample(lab, elapsed))
        finally:
            if process.poll() is None:
                command("docker", "stop", "-t", "2", lab.project + "-k6")
    summary = next((json.loads(line[6:]) for line in out.splitlines() if line.startswith("PP_K6 ")), None)
    if not summary:
        # k6 solo recibe rutas y parámetros de carga en la línea de comandos.
        raise RuntimeError(f"k6 {process.returncode} sin resumen. Revise la imagen, el montaje y la red.")
    report["k6"] = summary
    report["exitK6"] = process.returncode
    report["failures"] = sorted(set(re.findall(r"(\w+ HTTP \d+)", err)))
    metrics = summary["metrics"]
    report["operationsPerMinute"] = round(metrics.get("operations", {}).get("values", {}).get("rate", 0) * 60, 2)
    report["missed"] = [name for name, metric in metrics.items()
                        if any(not v["ok"] for v in metric.get("thresholds", {}).values())]
    print("k6", process.returncode, report["failures"], report["missed"], flush=True)


def run(lab, settings, outage=False, label="test"):
    before = integrity(lab, 0)
    require(consistent(before), "El laboratorio contiene operaciones sin conciliar")
    marker = before["lastNumber"]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    name = f"{stamp}-{label}-{settings['profile']}-{settings['scenario']}"
    report = {"utc": stamp, "settings": settings, "outage": outage, "before": before,
              "project": lab.project, "pass": False, "queue": []}
    file = lab.reports / (name + ".json")
    diagnostics = (HERE / "data/diagnostics.sql").read_text()

    def logs():
        return samples(command("docker", "logs", lab.container("portal")))

    def observe():
        state = queue(lab, marker)
        state["seconds"] = round(time.monotonic() - started, 3)
        report["queue"].append(state)
        return state

    print(name, flush=True)
    try:
        report["sqlBefore"] = lab.sql(diagnostics)
        offset = len(logs())
        if outage:
            lab.dc("stop", "erp")
        started = time.monotonic()
        try:
            load(lab, settings, report)
            report["generationSeconds"] = round(time.monotonic() - started, 3)
            state = observe()
            if outage:
                deadline = time.monotonic() + 35
                while not state["uncertain"] and time.monotonic() < deadline:
                    time.sleep(1)
                    state = observe()
                require(state["uncertain"] > 0, "No se observó la interrupción")
                report["uncertainBeforeRestart"] = state["uncertain"]
        finally:
            if outage:
                restart = time.monotonic()
                lab.dc("start", "erp")
        deadline = time.monotonic() + 90 + state["messages"] * 1.2
        while state["pending"] and time.monotonic() < deadline:
            time.sleep(2 if state["pending"] < 100 else 5)
            state = observe()
            if len(report["queue"]) % 6 == 0:
                report["resources"].append(resource_sample(lab, time.monotonic() - started))
                print("Pendientes", state["pending"], flush=True)
        if outage:
            report["recoverySeconds"] = round(time.monotonic() - restart, 3)
        report["outbox"] = timings(lab, marker)
        report["after"] = after = integrity(lab, marker)
        report["sqlAfter"] = lab.sql(diagnostics)
        report["probe"] = aggregate(logs()[offset:])
        metrics = report["k6"]["metrics"]
        created = metrics.get("create_ms", {}).get("values", {}).get("count", 0)
        submitted = metrics.get("submit_ms", {}).get("values", {}).get("count", 0)
        expected = settings["batch"] or submitted
        report["valid"] = (consistent(after) and created == after["created"]
                           and expected == submitted == after["confirmed"] == state["done"]
                           and not state["pending"] and not state["review"] and not state["rejected"])
        report["functional"] = (report["valid"] and not report["failures"]
                                and metrics.get("checks", {}).get("values", {}).get("fails") == 0
                                and metrics.get("iterations", {}).get("values", {}).get("count", 0) >= settings["users"]
                                and report["exitK6"] in (0, 99))
        if settings["profile"] == "smoke" and settings["scenario"] == "all":
            report["functional"] &= submitted > 0 and all(
                metrics.get(op + "_ms", {}).get("values", {}).get("count", 0) > 0
                for op in ("dashboard", "inventory", "customers", "orders", "detail", "create",
                           "edit", "integration", "attention", "audit", "searchCustomers", "searchProducts"))
        report["pass"] = report["functional"] and report["exitK6"] == 0
        print("Conciliación", report["valid"], "confirmados", after["confirmed"], flush=True)
        return report
    finally:
        file.write_text(json.dumps(report, indent=2), encoding="utf-8")

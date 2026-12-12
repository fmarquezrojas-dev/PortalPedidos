"""Consolidar informes locales completos sin tocar las mediciones originales."""
import argparse
import csv
import json
from pathlib import Path
import re
from statistics import mean

from lab import ROOT, require


def query_deltas(report):
    """Top por tiempo acumulado y búsquedas etiquetadas con dos lecturas de DMV."""
    def snapshot(key):
        return {(q["dbid"], q["hash"], q["category"]): q for q in report[key].get("queries", [])}

    before = snapshot("sqlBefore")
    rows = []
    for key, query in snapshot("sqlAfter").items():
        if key not in before:
            continue
        changes = {field: query[field] - before[key][field]
                   for field in ("calls", "elapsedUs", "logicalReads", "cpuUs")}
        if min(changes.values()) < 0 or not changes["calls"]:
            continue
        rows.append(dict(utc=report["utc"], dbid=key[0], hash=key[1], category=key[2], **changes))
    for rank, row in enumerate(sorted(rows, key=lambda x: -x["elapsedUs"])):
        if rank < 3 or row["category"].startswith("Search"):
            yield row


def resources(samples):
    data = {}
    for service in ("portal", "erp", "sql"):
        for field in ("cpu", "MiB"):
            values = [s[service][field] for s in samples]
            data[f"{service}_{field}_mean"] = round(mean(values), 2) if values else None
            data[f"{service}_{field}_peak"] = max(values, default=None)
    offsets = [s["guestOffsetMs"] for s in samples if "guestOffsetMs" in s]
    data.update(samples=len(samples), clockSamples=len(offsets),
                minOffsetMs=min(offsets, default=None), maxOffsetMs=max(offsets, default=None),
                maxUncertaintyMs=max((s["uncertaintyMs"] for s in samples if "uncertaintyMs" in s), default=None))
    return data


def collect(report, tables, env, label):
    utc = report["utc"]
    settings = report["settings"]
    metrics = {k: v["values"] for k, v in report["k6"]["metrics"].items()}

    def value(metric, field):
        return round(metrics.get(metric, {}).get(field, 0), 4)

    tables["runs"].append(dict(
        utc=utc, project=env["id"], data=env["size"], profile=settings["profile"],
        scenario=settings["scenario"], batch=settings["batch"], outage=int(report["outage"]),
        requestedVUs=settings["users"], sampledMaxVUs=value("vus", "max") or None,
        seconds=settings["seconds"], k6Ms=round(report["k6"]["durationMs"], 2),
        requests=value("http_reqs", "count"), rps=value("http_reqs", "rate"),
        errors=value("unexpected", "passes"), errorRate=value("unexpected", "rate"),
        conflicts=value("business_conflicts", "count"), checks=value("checks", "passes"),
        failedChecks=value("checks", "fails"), operationsPerMinute=report["operationsPerMinute"],
        initialOrders=report["before"]["orders"], **report["after"], **resources(report["resources"]),
        lockWaitMs=report["sqlAfter"]["lockWaitMs"] - report["sqlBefore"]["lockWaitMs"],
        waits=report["sqlAfter"]["lockWaits"] - report["sqlBefore"]["lockWaits"],
        exitK6=report["exitK6"], reconciliation=report["valid"], missed=" ".join(report["missed"]),
        label=label, hostSeconds=report["generationSeconds"], functional=report.get("functional"),
        passed=report["pass"], operations=value("operations", "count")))
    for key in sorted(metrics):
        if (key.endswith("_ms") or key == "http_req_duration") and value(key, "count"):
            tables["scenarios"].append(dict(utc=utc, operation=key, **{
                field: value(key, field) for field in ("count", "avg", "med", "p(90)", "p(95)", "p(99)", "max")}))
    for route, data in sorted(report["probe"].items()):
        if "Commands" in data and route != "GET /":
            tables["ef"].append(dict(utc=utc, route=route, requests=data["ms"]["count"], **{
                f"{key}_{field}": vals[field] for key, vals in data.items() for field in ("avg", "p95", "max")}))
    tables["queries"].extend(query_deltas(report))
    box = report["outbox"]
    if box:
        queue = report["queue"]
        groups = dict(claim=box["claimMs"], http=report["probe"].get("erp_POST", {}).get("ms", {}),
                      attempt=box["attemptMs"], total=box["totalMs"])
        tables["outbox"].append(dict(
            utc=utc, completed=box["completed"], generationSeconds=report["generationSeconds"],
            elapsedMs=box["elapsedMs"], afterLastMs=box["afterLastMs"], perMinute=box["perMinute"],
            retries=box["retries"], recovered=report.get("uncertainBeforeRestart"),
            recoverySeconds=report.get("recoverySeconds"), pendingPeak=max(q["pending"] for q in queue),
            oldestMs=max(q["oldestMs"] for q in queue), pending=queue[-1]["pending"], review=queue[-1]["review"],
            **{f"{k}_{f}": v.get(f) for k, v in groups.items() for f in ("avg", "med", "p90", "p95", "p99", "max")},
            httpSamples=groups["http"].get("count", 0), rejected=queue[-1]["rejected"],
            uncertain=queue[-1]["uncertain"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="+")
    parser.add_argument("--output", type=Path, required=True, help="Directorio nuevo de CSV")
    args = parser.parse_args()
    tables = {key: [] for key in ("runs", "scenarios", "outbox", "ef", "catalog", "queries")}
    seen = set()
    for lab_id in args.ids:
        require(re.fullmatch("[a-f0-9]{16}", lab_id), "Identificador no válido")
        folder = ROOT / "artifacts" / ("portalpedidos-perf-" + lab_id)
        env = json.loads((folder / "environment.json").read_text(encoding="utf-8"))
        require(env["id"] == lab_id, "Entorno ajeno")
        for i, row in enumerate(env["syncs"], 1):
            tables["catalog"].append(dict(project=lab_id, data=env["size"], iteration=i,
                                          **{k: round(row[k], 3) for k in
                                             ("ms", "Commands", "Tracked", "Saved", "SqlMs", "TxMs")},
                                          version=row.get("version"), bytes=row.get("bytes")))
        for file in sorted(folder.glob("2*.json")):
            report = json.loads(file.read_text(encoding="utf-8"))
            require(report["project"] == folder.name and "valid" in report
                    and report["utc"] not in seen, f"Informe ajeno, incompleto o repetido: {file.name}")
            seen.add(report["utc"])
            collect(report, tables, env, "warmup" if "-warmup-" in file.name else "test")

    args.output.mkdir(parents=True, exist_ok=False)
    for name, rows in tables.items():
        if rows:
            with (args.output / (name + ".csv")).open("x", newline="", encoding="utf-8") as output:
                writer = csv.DictWriter(output, fieldnames=rows[0].keys(), lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        print(name, len(rows))


if __name__ == "__main__":
    main()

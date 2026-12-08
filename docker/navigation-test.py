"""Mide la navegación de lectura en la instalación Docker local, conservando sesión y caché."""
import argparse
import json
import math
import runpy
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from capture_browser import chromium, login


ROOT = Path(__file__).resolve().parents[1]
PROBE = Path(__file__).with_name("navigation-probe.js")
LIST_READY = "main:has(tbody tr, #empty) .register input:not([type=hidden])"


def run(command, data=None):
    return subprocess.run(command, input=data, text=True, encoding="utf-8", capture_output=True,
                          check=True, timeout=40).stdout


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def summary(rows):
    groups = {}
    for row in rows:
        groups.setdefault(row["action"], []).append(row)
    result = {}
    for action, samples in groups.items():
        first = samples[0]
        last_lap = max(s["lap"] for s in samples)
        n = (last_lap - 1) // 3
        def describe(values):
            values = sorted(values)
            return {"n": len(values), "median": round(statistics.median(values), 1),
                    "p95": round(values[math.ceil(len(values) * .95) - 1], 1)}
        result[action] = {"first": round(first["readyMs"], 1)}
        if n > 0:
            for label, group in [("early", [s for s in samples if 2 <= s["lap"] < 2+n]),
                                 ("late", [s for s in samples if s["lap"] > last_lap-n])]:
                result[action][label] = describe([s["readyMs"] for s in group])
        for label, low, high in [("minute0to4", 0, 4), ("minute15to20", 15, 20)]:
            values = [s["readyMs"] for s in samples
                      if low * 60000 <= s["start"] - rows[0]["start"] < high * 60000]
            if values:
                result[action][label] = describe(values)
    return result


class Network:
    def __init__(self, page):
        self.cdp = page.context.new_cdp_session(page)
        self.cdp.send("Network.enable")
        self.records = {}
        self.cdp.on("Network.requestWillBeSent", self.request)
        self.cdp.on("Network.responseReceived", self.response)
        self.cdp.on("Network.responseReceivedExtraInfo", lambda e: self.update(e, wire=e["statusCode"]))
        self.cdp.on("Network.loadingFinished", lambda e: self.update(e, bytes=e["encodedDataLength"]))
        self.cdp.on("Network.requestServedFromCache", lambda e: self.update(e, cached=True))

    def request(self, event):
        url = urlsplit(event["request"]["url"])
        if url.scheme in ("https", "http"):
            self.records[event["requestId"]] = dict(host=url.netloc, path=url.path, type=event["type"],
                                                    started=event["wallTime"] * 1000)

    def update(self, event, **fields):
        if record := self.records.get(event["requestId"]):
            record.update(fields)

    def response(self, event):
        r = event["response"]
        self.update(event, status=r["status"], disk=r["fromDiskCache"])
        t = r.get("timing", {})
        if t.get("receiveHeadersStart", -1) >= 0 and t.get("sendStart", -1) >= 0:
            self.update(event, ttfb=round(t["receiveHeadersStart"] - t["sendStart"], 2))


class Tour:
    def __init__(self, page, folder, pace, marker=None):
        self.page, self.folder, self.pace = page, folder, pace
        self.marker = marker
        self.network = Network(page)
        self.rows = []
        self.lap = 0

    def action(self, name, control, path, ready, *, document=True, escape=False, focus=False):
        page = self.page
        index = len(self.rows)
        if self.marker:
            self.marker(f"SELECT 1 /*nav:start-{index}*/", marker=True)
        page.evaluate("spec => armNavigationProbe(spec)", dict(paths=[path], ready=ready,
                      document=document, escape=escape, focus=focus))
        if escape:
            page.keyboard.press("Escape")
        else:
            control.click()
        page.wait_for_function("window.probeResult", timeout=12000)
        row = page.evaluate("""isDocument => {
            const nav = performance.getEntriesByType('navigation')[0];
            const headers = performance.timeOrigin + nav.responseStart;
            return {...probeResult, navTtfb: nav.responseStart - nav.requestStart,
                ...(isDocument ? {
                    clickToHeadersMs: headers - probeResult.start,
                    htmlTransferMs: nav.responseEnd - nav.responseStart,
                    lastByteToInteractiveMs: nav.domInteractive - nav.responseEnd,
                    interactiveToReadyMs: probeResult.start + probeResult.readyMs
                        - performance.timeOrigin - nav.domInteractive
                } : {}),
                firstPaint: performance.getEntriesByName('first-contentful-paint')[0]?.startTime,
                origin: performance.timeOrigin, rows: document.querySelectorAll('main tbody tr').length};
        }""", document)
        row.update(lap=self.lap, action=name, kind="document" if document else "panel")
        if self.marker:
            self.marker(f"SELECT 1 /*nav:end-{index}*/", marker=True)
        # Intervalo de lectura fuera del cronómetro; permite completar también recursos tardíos.
        if self.pace:
            page.wait_for_timeout(self.pace * 1000)
        row["requests"] = list(self.network.records.values())
        self.network.records.clear()
        self.rows.append(row)
        with (self.folder / "actions.jsonl").open("a", encoding="utf-8") as stream:
            print(json.dumps(row, ensure_ascii=False), file=stream)

    def module(self, name, path, ready=LIST_READY):
        self.action(name, self.page.locator(f'#portal-sidebar a[href="{path}"]'), path, ready)

    def panel(self, name, path, selector):
        link = self.page.locator(selector).first
        link.scroll_into_view_if_needed()
        position = self.page.evaluate("scrollY")
        url = self.page.url
        for _ in range(2):
            self.action(name + " · abrir", link, path, "dialog[open] [data-panel-heading]:focus",
                        document=False, focus=True)
            self.action(name + " · cerrar", None, path, selector + ":focus",
                        document=False, escape=True, focus=True)
            assert self.page.url == url and self.page.evaluate("scrollY") == position

    def dashboard(self, label):
        self.module(label, "/Dashboard", "main:has(h1) a.stat")

    def loop(self):
        page = self.page
        self.module("Pedidos", "/Orders")
        order = page.locator("tbody .record-link").first
        detail = urlsplit(order.get_attribute("href")).path
        self.action("Detalle de pedido", order, detail, 'main a[href*="/Orders/Print/"]')
        self.action("Volver a pedidos", page.get_by_role("link", name="Volver a pedidos"),
                    "/Orders", LIST_READY)
        self.module("Clientes", "/Customers")
        self.panel("Ficha de cliente", "/Customers", "tbody .record-link")
        self.module("Cartera", "/CustomerPortfolio")
        self.module("Equipos", "/Teams")
        self.module("Integraciones · atención", "/Integration/Attention", "main:has(.stats) #orderNumber")
        self.action("Integraciones · monitor", page.get_by_role("link", name="Monitor completo e historial"),
                    "/Integration", LIST_READY)
        self.module("Auditoría", "/Audit")
        self.panel("Evento de auditoría", "/Audit", "tbody .record-link")
        self.module("Clientes · alternar", "/Customers")
        self.module("Auditoría · alternar", "/Audit")
        self.dashboard("Resumen")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--minutes", type=float, default=16)
    parser.add_argument("--pace", type=float, default=1.65, help="Segundos de lectura tras cada acción")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--channel", choices=["msedge", "chrome"], help="Navegador instalado para la prueba")
    parser.add_argument("--sql-markers", action="store_true",
                        help="Emite marcas antes y después en una captura SQL simultánea")
    args = parser.parse_args()
    if args.minutes <= 0 or args.pace < 0:
        parser.error("Duración positiva y pausa de lectura mayor o igual a cero")
    args.output.mkdir(parents=True, exist_ok=True)
    if (args.output / "actions.jsonl").exists():
        parser.error("La carpeta ya contiene una medición. Usa una carpeta nueva.")
    compose = ["docker", "compose", "--project-directory", str(ROOT)]
    host, port = run(compose + ["port", "portal", "8443"]).strip().split(":")
    assert host == "127.0.0.1", host
    demo = SimpleNamespace(PRIVATE=ROOT / ".docker-local", BASE="https://localhost:" + port,
                           COMPOSE=compose, process=run)
    ids = run(compose + ["ps", "-q", "portal", "erp", "sql"]).split()
    containers = json.loads(run(["docker", "inspect", *ids]))
    services = {c["Name"].strip("/"): c["Image"] for c in containers}
    environment = {"url": demo.BASE, "images": services, "role": "admin", "pace": args.pace}
    def stats():
        return {"utc": datetime.now(timezone.utc).isoformat(), "services": [
            json.loads(line) for line in run(["docker", "stats", "--no-stream", "--format", "{{json .}}",
                                              *services]).splitlines()]}
    samples = [stats()]
    errors = []
    with chromium(demo, channel=args.channel) as browser:
        page = login(browser, demo, "admin", errors)
        page.set_viewport_size({"width": 1440, "height": 900})
        page.set_default_timeout(12000)
        page.context.add_init_script(path=PROBE)
        page.evaluate(PROBE.read_text(encoding="utf-8"))
        marker = runpy.run_path(str(Path(__file__).with_name("navigation-sql.py")))["sql"] if args.sql_markers else None
        tour = Tour(page, args.output, args.pace, marker)
        environment.update(browser=browser.version, channel=args.channel or "chromium",
                           start=datetime.now(timezone.utc).isoformat())
        write(args.output / "environment.json", environment)
        start = time.monotonic()
        tour.dashboard("Resumen · entrada")
        while time.monotonic() - start < args.minutes * 60 or not tour.lap:
            tour.lap += 1
            tour.loop()
            print(f"Vuelta {tour.lap} completa ({time.monotonic() - start:.0f} s)", flush=True)
            samples.append(stats())
            write(args.output / "docker.json", samples)
        environment.update(end=datetime.now(timezone.utc).isoformat(), laps=tour.lap,
                           seconds=round(time.monotonic() - start, 1), pageErrors=errors)
        write(args.output / "environment.json", environment)
        write(args.output / "summary.json", summary(tour.rows))
    assert not errors, errors


if __name__ == "__main__":
    main()

"""Lee el lote diario por SQL y recorre sus pantallas en Chromium. No ejecuta la preparación."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
import runpy

from capture_browser import chromium, login

review = runpy.run_path(str(Path(__file__).with_name("revision-comercial.py")))
rows, oid, demo = (review[k] for k in ("rows", "oid", "demo"))
require = review["require"]


def snapshot():
    return {
        "teams": rows("""SELECT t.Id,t.Code,t.Name,t.IsActive,u.Email supervisor,m.Id membership,s.Email seller
            FROM SalesTeams t JOIN AspNetUsers u ON u.Id=t.SupervisorUserId JOIN SalesTeamMembers m ON m.SalesTeamId=t.Id
            JOIN AspNetUsers s ON s.Id=m.UserId WHERE m.LeftAtUtc IS NULL AND s.IsActive=1 AND u.IsActive=1 ORDER BY t.Code,s.Email"""),
        "accounts": rows("SELECT Id,Email,IsActive FROM AspNetUsers ORDER BY Id"),
        "assignments": rows("SELECT Id,CustomerId,SalesTeamMemberId FROM CustomerAssignments ORDER BY Id"),
        "orders": rows("""SELECT o.Id,o.PublicNumber,o.Status,o.ExternalOrderId,o.CustomerCode,o.CustomerName,o.CustomerId,
            t.Code AS Team,o.Subtotal,o.Currency,u.Email seller FROM SalesOrders o LEFT JOIN SalesTeams t ON t.Id=o.SalesTeamId
            JOIN AspNetUsers u ON u.Id=o.OwnerUserId ORDER BY o.PublicNumber"""),
        "messages": rows("""SELECT Id,OrderId,IdempotencyKey,Status,AttemptCount,NextAttemptAtUtc,PayloadHash FROM OutboxMessages ORDER BY Id"""),
        "attempts": rows("SELECT Id,MessageId,Operation,ResultCode,HttpStatus FROM IntegrationAttempts ORDER BY Id"),
        "history": rows("SELECT Id,OrderId,PreviousStatus,NewStatus,Reason FROM OrderStatusHistories ORDER BY Id"),
        "receipts": rows("""SELECT Id,ExternalReference,IdempotencyKey,PayloadHash,ExternalOrderId,Status,ResultCode,ResultMessage
            FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts ORDER BY Id"""),
        "reserves": rows("SELECT ItemCode,Reserved FROM ErpSimulatorDockerDemo.dbo.ErpStocks ORDER BY ItemCode,WarehouseCode"),
        "audit": rows("""SELECT Id,Action,EntityId FROM AuditEvents WHERE Action LIKE 'Demo.%' OR Action LIKE 'Order.%'
            OR Action LIKE 'SalesTeam.%' OR Action LIKE 'CustomerPortfolio.%' OR Action='User.Created' ORDER BY Id"""),
    }


def verify_db(db):
    by_id = {r["Id"].lower(): r for r in db["orders"]}
    require(len(db["teams"]) == 10 and len({t["Id"] for t in db["teams"] if t["IsActive"]}) == 5, "Equipos o miembros inesperados.")
    baseline = json.loads((review["ART"] / "antes.json").read_text(encoding="utf-8"))
    for prior in baseline["orders"]:
        require(all(by_id[prior["Id"].lower()].get(k) == v for k, v in prior.items()), "Cambió un pedido histórico.")
    require(len(by_id) == len(baseline["orders"]) + 10, "Total de pedidos inesperado.")
    for n, state in enumerate(review["STATES"], 1):
        key = oid(n)
        order = by_id[key]
        require(order["Status"] == state and order["Currency"] == "PEN", f"Estado o moneda de {key}.")
        histories = [h for h in db["history"] if h["OrderId"].lower() == key]
        expected = ["Draft"] + (["Queued"] if state in ("Confirmed","Rejected","Queued") else [])
        if state in ("Confirmed","Rejected","Cancelled"):
            expected.append(state)
        require([h["NewStatus"] for h in histories] == expected, "Historial inesperado.")
        messages = [m for m in db["messages"] if m["OrderId"].lower() == key]
        receipts = [r for r in db["receipts"] if r["ExternalReference"].lower() == key]
        require(len(messages) == int("Queued" in expected) and len(receipts) == int(state in ("Confirmed","Rejected")), "Cardinalidad de integración.")
        if state == "Cancelled":
            require(histories[-1]["Reason"] == review["REASONS"][n], "Motivo de cancelación.")
        if messages:
            m, = messages
            attempts = [a for a in db["attempts"] if a["MessageId"] == m["Id"]]
            require(m["IdempotencyKey"].lower() == key, "Clave del mensaje.")
            if state == "Queued":
                require(m["Status"] == "Pending" and m["NextAttemptAtUtc"].startswith("2099-01-01")
                        and m["AttemptCount"] == 0 and not attempts, "Programación de revisión.")
            else:
                r, = receipts
                a, = attempts
                require(r["PayloadHash"] == m["PayloadHash"] and r["IdempotencyKey"].lower() == key
                        and a["Operation"] == "Submit" and a["HttpStatus"] == 200 and a["ResultCode"] == r["ResultCode"], "Recibo e intento ERP.")
                reserve, = [s["Reserved"] for s in db["reserves"] if s["ItemCode"] == review["PRODUCTS"][n-1]]
                if state == "Confirmed":
                    require(r["ExternalOrderId"] == order["ExternalOrderId"] and r["ResultCode"] == "ORDER_ACCEPTED" and reserve == n, "Reserva del SKU exclusivo.")
                else:
                    require(r["ResultCode"] == "PRICE_CHANGED" and r["ResultMessage"] in histories[-1]["Reason"] and reserve == 0, "Rechazo comercial.")
    return by_id


def order_numbers(page):
    return sorted(int(text.strip("#")) for text in page.locator("tbody .record-link").all_text_contents())


def visit_orders(page, visible):
    page.goto("/Orders")
    counts = Counter(o["Status"] for o in visible)
    tabs = {}
    for index, state in enumerate([None, "Draft", "Queued", "Confirmed", "Rejected", "Cancelled"]):
        page.locator("nav.tabs a").nth(index).click()
        expected = sorted(o["PublicNumber"] for o in visible if not state or o["Status"] == state)
        require(order_numbers(page) == expected, f"Listado de {state}.")
        metrics = [int(x) for x in page.locator(".stat-value").all_text_contents()]
        footer = page.locator(".table-foot > span").inner_text()
        require(metrics == [len(visible), counts["Confirmed"], counts["Queued"]] and
                re.search(r"\b" + str(len(expected)) + r" registros?\b", footer), f"Contadores de {state}.")
        tabs[state or "Todos"] = {"numbers": expected, "metrics": metrics, "footer": footer}
    return tabs


def verify_ui(db, by_id):
    errors, result = [], {}
    with chromium(demo) as browser:
        admin = login(browser, demo, "admin", errors)
        admin.goto("/Teams")
        codes = sorted(admin.locator("tbody td:first-child .secondary-line").all_text_contents())
        require(codes == sorted({t["Code"] for t in db["teams"]}), "Listado de equipos.")
        require(admin.locator(".stat-value").all_text_contents() == ["5","5","0"], "Contadores de equipos.")
        result["admin"] = {"teams": codes, "orders": visit_orders(admin, db["orders"])}
        for alias, path in [("rev.sierra.a", "MyPortfolio"), ("rev.sup.andes", "TeamPortfolio")]:
            page = login(browser, demo, alias, errors)
            email = alias + "@portal.test"
            allowed = {t["Code"] for t in db["teams"] if t["supervisor"] == email}
            visible = [o for o in db["orders"] if o["seller"] == email or o.get("Team") in allowed]
            checks = visit_orders(page, visible)
            page.goto("/" + path)
            clients = sorted(page.locator("tbody td:first-child .secondary-line").all_text_contents())
            require(clients == sorted(o["CustomerCode"] for o in visible), "Cartera incorrecta.")
            own = visible[0]
            foreign = by_id[oid(1)]
            direct = {}
            for route, field in [("Orders","Id"), (path,"CustomerId")]:
                for label, record, status in [("propio",own,200),("ajeno",foreign,404)]:
                    response = page.goto(f"/{route}/Details/{record[field]}")
                    require(response.status == status and "/Account/" not in page.url, "Alcance por URL " + route)
                    direct[route + "/" + label] = response.status
            for label, record, status in [("propio",own,200),("ajeno",foreign,404)]:
                team = next(t for t in db["teams"] if t["Code"] == record["Team"])
                response = page.goto("/Teams/Details/" + team["Id"])
                require(response.status == status, "Alcance de la ficha de equipo.")
                direct["Teams/" + label] = response.status
            result[alias] = {"orders": checks, "clients": clients, "direct": direct}
        require(not errors, "Errores de página en Chromium.")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etapa", choices=["inicial","repeticion","reapertura"])
    args = parser.parse_args()
    review["connect"]()
    db = snapshot()
    by_id = verify_db(db)
    report = {"db": db, "ui": verify_ui(db, by_id),
              "verified": datetime.now(timezone(timedelta(hours=-5))).isoformat(timespec="seconds")}
    path = review["ART"] / (args.etapa + ".json")
    if args.etapa != "inicial":
        original = json.loads((review["ART"] / "inicial.json").read_text(encoding="utf-8"))
        require(original["db"] == db and original["ui"] == report["ui"], "Hay cambios frente a la primera verificación.")
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Verificado {args.etapa}: {len(db['orders'])} pedidos. {report['verified']}")

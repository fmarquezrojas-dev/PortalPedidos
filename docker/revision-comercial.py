"""Preparación explícita del lote REV-COM-1 en la copia diaria de Windows."""
import argparse
from datetime import datetime, timedelta, timezone
import importlib.util
import json
import msvcrt
import os
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import urlsplit
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
spec = importlib.util.spec_from_file_location("demo", HERE / "functional-test.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)
TOKEN = "__RequestVerificationToken"
LOT = "REV-COM-1"
ART = ROOT / "artifacts/revision-comercial"
TEAM_DEFINITIONS = json.loads((ROOT / "src/Portal.Web/Development/commercial-teams.json").read_text(encoding="utf-8"))
TEAMS = [(t["region"], t["name"], t["supervisor"]) for t in TEAM_DEFINITIONS]
PRODUCTS = ["P001", "REV-A01", "P003", "REV-R01", "P005", "P006", "REV-A02", "P008", "REV-R02", "P010"]
STATES = ["Draft", "Confirmed", "Queued", "Rejected", "Cancelled"] * 2
REASONS = {5: "El cliente reprogramó la obra.", 10: "El cliente retiró la solicitud de cotización."}


def oid(n):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"portalpedidos:revision-comercial:v1:{n}"))


def seller(n):
    return TEAM_DEFINITIONS[(n-1)//2]["members"][(n-1)%2] + "@portal.test"


def customer(n):
    return f"C{n:03d}" if n < 10 else "REV-C10"


def rows(query):
    # SQL Server divide FOR JSON largo en filas de 2033 caracteres.
    output = demo.execute_sql(query + " FOR JSON PATH;")
    return json.loads("".join(output.splitlines()) or "[]")


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def connect():
    endpoint = demo.process(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"]).strip()
    if not os.environ.get("DOCKER_CONTEXT"):
        endpoint = os.environ.get("DOCKER_HOST") or endpoint
    require(endpoint.startswith("npipe://"), "Se requiere el motor local de Docker Desktop.")
    demo.COMPOSE = ["docker", "compose", "-f", str(ROOT / "compose.yaml")]
    require(json.loads(demo.process(demo.COMPOSE + ["config", "--format", "json"]))["name"] == "portalpedidos-demo",
            "Se requiere el proyecto diario portalpedidos-demo.")
    for svc in ["sql", "erp", "portal"]:
        cid = demo.process(demo.COMPOSE + ["ps", "-q", svc]).strip()
        owner = demo.process(["docker", "inspect", "-f", '{{index .Config.Labels "com.docker.compose.project.working_dir"}}', cid]).strip()
        require(Path(owner).resolve() == ROOT, "Contenedor de otra copia.")
    port = demo.process(demo.COMPOSE + ["port", "portal", "8443"]).strip()
    require(re.fullmatch(r"127\.0\.0\.1:\d+", port), "Publicación HTTPS inesperada.")
    demo.BASE = "https://localhost:" + port.split(":")[1]
    for file, key, name in [("portal", "PortalDb", "PortalPedidosDockerDemo"), ("erp", "ErpSimulatorDb", "ErpSimulatorDockerDemo")]:
        cfg = json.loads((demo.PRIVATE / (file + ".json")).read_text(encoding="utf-8-sig"))
        parts = dict(p.split("=", 1) for p in cfg["ConnectionStrings"][key].split(";") if "=" in p)
        require(parts.get("Server") == "sql,1433" and parts.get("Database") == name, "Destino SQL inesperado.")


def session(email):
    client = demo.Session()
    client.login(email)
    return client


def form(client, path):
    status, url, body = client.request(path)
    require(status == 200 and "/Account/" not in url, f"Formulario inaccesible {path} ({status}).")
    return demo.Form(body).inputs


def post(client, path, fields, target):
    status, url, _ = client.request(path, fields)
    require(status == 200 and urlsplit(url).path.lower().startswith(target.lower()), f"Operación {path} no confirmada ({status}, {urlsplit(url).path}).")


def account(admin, email, role):
    q = f"""SELECT u.IsActive,r.Name FROM AspNetUsers u LEFT JOIN AspNetUserRoles ur ON ur.UserId=u.Id
        LEFT JOIN AspNetRoles r ON r.Id=ur.RoleId WHERE u.Email='{email}'"""
    if not rows(q):
        pw = (demo.PRIVATE / "seed-password").read_text().strip()
        post(admin, "/Users/Create", {TOKEN: form(admin, "/Users/Create")[TOKEN], "Email": email,
             "Password": pw, "ConfirmPassword": pw, "Roles": role, "IsActive": "true", "Reason": LOT + " · alta comercial de prueba"}, "/Users/Edit/")
    require(rows(q) == [{"IsActive": True, "Name": role}], "Cuenta incompatible: " + email)


def team(admin, region, name, supervisor):
    code = "REV-" + region.upper()
    q = f"""SELECT t.Id,t.Name,t.IsActive,u.Email FROM SalesTeams t JOIN AspNetUsers u ON u.Id=t.SupervisorUserId WHERE t.Code='{code}'"""
    if not rows(q):
        post(admin, "/Teams/Create", {TOKEN: form(admin, "/Teams/Create")[TOKEN], "Name": name, "Code": code,
             "SupervisorEmail": supervisor, "ConfirmSupervisorAssignment": "true"}, "/Teams/Details/")
    record, = rows(q)
    require(record["IsActive"] and (record["Name"], record["Email"]) == (name, supervisor), "Equipo incompatible: " + code)
    return record["Id"]


def member(admin, team_id, email):
    q = f"""SELECT SalesTeamId FROM SalesTeamMembers m JOIN AspNetUsers u ON u.Id=m.UserId
            WHERE u.Email='{email}' AND m.LeftAtUtc IS NULL"""
    if not rows(q):
        fields = form(admin, "/Teams/Details/" + team_id)
        post(admin, "/Teams/AddMember/" + team_id, {TOKEN: fields[TOKEN], "TeamId": team_id, "SellerEmail": email,
             "RowVersion": fields["RowVersion"]}, "/Teams/Details/" + team_id)
    require(rows(q) == [{"SalesTeamId": team_id}], "Membresía incompatible: " + email)


def assign(admin, cid, email):
    q = f"""SELECT u.Email FROM CustomerAssignments a JOIN SalesTeamMembers m ON m.Id=a.SalesTeamMemberId
            JOIN AspNetUsers u ON u.Id=m.UserId WHERE a.CustomerId='{cid}' AND a.EndedAtUtc IS NULL"""
    if not rows(q):
        fields = form(admin, "/CustomerPortfolio/Details/" + cid)
        require(not fields.get("ExpectedAssignmentId"), "Cliente ocupado.")
        post(admin, "/CustomerPortfolio/Assign", {TOKEN: fields[TOKEN], "CustomerId": cid, "SellerEmail": email,
             "Reason": LOT + " · cartera de demostración"}, "/CustomerPortfolio/Details/" + cid)
    require(rows(q) == [{"Email": email}], "Se conserva la asignación previa del cliente " + cid)


def change_order(n, state, actor):
    key = oid(n)
    action = "Cancel" if state == "Cancelled" else "Submit"
    path = "/Orders/" + action + "/" + key
    fields = form(actor, path)
    data = {k: fields[k] for k in (TOKEN, "RowVersion", "Id")}
    if state == "Cancelled":
        data.update(Reason=REASONS[n], ConfirmCancellation="true")
    else:
        data["ConfirmSubmission"] = "true"
    if state in ("Queued", "Rejected"):
        demo.process(demo.COMPOSE + ["run", "--rm", "-T", "--no-deps", "-v", str(ART / "tool") + ":/review:ro",
            "-v", str(demo.PRIVATE / "seed-password") + ":/run/secrets/seed-password:ro",
            "--entrypoint", "/bin/bash", "portal", "/entrypoint.sh", "/review/RevisionComercial.dll", key])
    else:
        post(actor, path, data, "/Orders/Details/" + key)


def prepare_order(n, cid, tid):
    key = oid(n)
    email = seller(n)
    sku = PRODUCTS[n-1]
    q = f"""SELECT o.Status,o.CustomerId,o.SalesTeamId,u.Email,l.ItemCode,l.Quantity
            FROM SalesOrders o JOIN AspNetUsers u ON u.Id=o.OwnerUserId JOIN SalesOrderLines l ON l.OrderId=o.Id
            WHERE o.Id='{key}'"""
    current = rows(q)
    actor = None
    if not current:
        actor = session(email)
        fields = form(actor, "/Orders/Create")
        product, = rows(f"SELECT Id FROM Products WHERE ExternalCode='{sku}' AND IsActive=1")
        when = datetime.now(timezone(timedelta(hours=-5))).date() + timedelta(days=45)
        code, = rows(f"SELECT ExternalCode FROM Customers WHERE Id='{cid}'")
        lookup = lambda action, value: demo.smoke.search_option(lambda url: actor.request(url)[1:], action, value)
        customer_proof = lookup("SearchCustomers", code["ExternalCode"])["proof"]
        product_proof = lookup("SearchProducts", sku)["proof"]
        post(actor, "/Orders/Create", {TOKEN: fields[TOKEN], "CatalogVersion": fields["CatalogVersion"], "DraftId": key,
             "RequestedDate": when.isoformat(), "CustomerId": cid, "Lines[0].ProductId": product["Id"],
             "CustomerProof": customer_proof, "Lines[0].Proof": product_proof, "Lines[0].Quantity": str(n)}, "/Orders/Details/" + key)
        current = rows(q)
    item, = current
    require((item["CustomerId"], item["SalesTeamId"], item["Email"], item["ItemCode"], item["Quantity"]) ==
            (cid, tid, email, sku, n), "El pedido existente difiere del lote: " + key)
    state = STATES[n-1]
    if item["Status"] == "Draft" and state != "Draft":
        change_order(n, state, actor or session(email))
    if state in ("Confirmed", "Rejected"):
        for _ in range(40):
            persisted = rows(q)[0]["Status"]
            if persisted != "Queued":
                break
            time.sleep(1)
        require(persisted == state, f"Pedido {key}: {persisted}, se esperaba {state}.")
    elif state == "Queued":
        scheduled = rows(f"""SELECT m.Status,m.NextAttemptAtUtc FROM OutboxMessages m
            WHERE m.OrderId='{key}' AND m.IdempotencyKey=m.OrderId""")
        released = rows(f"SELECT Id FROM AuditEvents WHERE Action='Demo.DispatchReleased' AND CorrelationId='{key}'")
        require(len(scheduled) == 1 and (released or (rows(q)[0]["Status"] == "Queued"
                and scheduled[0]["Status"] == "Pending" and scheduled[0]["NextAttemptAtUtc"].startswith("2099-01-01"))),
                "Falta la programación o liberación de " + key)
    else:
        require(rows(q)[0]["Status"] == state, "Estado inesperado: " + key)


def prepare():
    admin = session("admin@portal.test")
    baseline = ART / "antes.json"
    if not baseline.exists():
        keys = ",".join("'" + oid(n) + "'" for n in range(1, 11))
        inventory = {"orders": rows(f"SELECT Id,PublicNumber,Status,ExternalOrderId FROM SalesOrders WHERE Id NOT IN ({keys}) ORDER BY PublicNumber"),
                     "teams": rows("SELECT Code FROM SalesTeams ORDER BY Code"),
                     "assignments": rows("SELECT Id FROM CustomerAssignments ORDER BY Id"),
                     "stock": rows("SELECT ItemCode,Reserved FROM ErpSimulatorDockerDemo.dbo.ErpStocks WHERE Reserved<>0"),
                     "counts": rows("""SELECT (SELECT COUNT(*) FROM OutboxMessages) messages,
                                (SELECT COUNT(*) FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts) receipts""")}
        temporary = baseline.with_suffix(".tmp")
        temporary.write_text(json.dumps(inventory, indent=2), encoding="utf-8")
        temporary.replace(baseline)
    pending_build = any(not rows(f"SELECT Id FROM SalesOrders WHERE Id='{oid(n)}' AND Status<>'Draft'") for n in [3, 4, 8, 9])
    if pending_build:
        subprocess.run(["dotnet", "publish", str(HERE / "RevisionComercial"), "-c", "Release",
                        "-o", str(ART / "tool"), "-p:UseAppHost=false"], check=True)
    demo.execute_sql((HERE / "revision-catalogo.sql").read_text(encoding="utf-8"))
    if not rows("SELECT Id FROM Products WHERE ExternalCode='REV-R02'"):
        demo.process(demo.COMPOSE + ["exec", "-T", "portal", "/bin/bash", "/entrypoint.sh", "Portal.Web.dll", "--sync-catalog"])
    for index, (region, name, supervisor) in enumerate(TEAMS):
        supervisor = f"rev.sup.{supervisor}@portal.test"
        account(admin, supervisor, "SupervisorComercial")
        tid = team(admin, region, name, supervisor)
        for n in (2*index+1, 2*index+2):
            email = seller(n)
            account(admin, email, "Vendedor")
            member(admin, tid, email)
            client, = rows(f"SELECT Id FROM Customers WHERE ExternalCode='{customer(n)}' AND IsActive=1")
            assign(admin, client["Id"], email)
            prepare_order(n, client["Id"], tid)
            print(f"{LOT} {n}/10 verificado.", flush=True)


def release():
    keys = ",".join("'" + oid(n) + "'" for n in [3, 8])
    demo.execute_sql(f"""BEGIN TRAN;
        DECLARE @released TABLE (OrderId uniqueidentifier);
        UPDATE m SET NextAttemptAtUtc=SYSUTCDATETIME()
        OUTPUT inserted.OrderId INTO @released
        FROM OutboxMessages m JOIN SalesOrders o ON o.Id=m.OrderId
        WHERE o.Id IN ({keys}) AND o.Status='Queued' AND m.Status='Pending' AND m.AttemptCount=0
          AND m.IdempotencyKey=o.Id AND m.NextAttemptAtUtc='20990101';
        INSERT AuditEvents(ActorUserId,ActorType,Action,EntityType,EntityId,OccurredAtUtc,CorrelationId,SummaryJson)
          SELECT NULL,'System','Demo.DispatchReleased','SalesOrder',CONVERT(nvarchar(36),OrderId),
            SYSUTCDATETIME(),OrderId,'{{"lot":"REV-COM-1"}}' FROM @released;
        COMMIT;""")
    print("Liberación completada. El trabajador atiende los mensajes que estaban programados.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("accion", choices=["preparar", "liberar"])
    args = parser.parse_args()
    connect()
    ART.mkdir(parents=True, exist_ok=True)
    with (ART / "revision.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        prepare() if args.accion == "preparar" else release()

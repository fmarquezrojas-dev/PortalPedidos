"""Preparación local y control de propiedad de los recursos de rendimiento."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
K6 = "grafana/k6:2.4.0@sha256:d41bb79cd8de5a7ad619b53570e3712633e8bff0937010a5c6c57a4747e7a276"
SIZES = {"small": (100, 100, 500), "medium": (1000, 2000, 5000), "large": (5000, 10000, 20000)}
DATABASES = {"PortalPedidosDockerDemo", "ErpSimulatorDockerDemo"}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def command(*args, cwd=ROOT, stdin=None, timeout=180, env=None):
    result = subprocess.run(args, cwd=cwd, input=stdin, text=True, encoding="utf-8",
                            errors="replace", capture_output=True, timeout=timeout, env=env)
    if result.returncode:
        # No volcar configuración, solicitudes o registros de las aplicaciones.
        diagnostic = (result.stdout + result.stderr).splitlines()
        safe = [line[:260] for line in diagnostic if re.search(
            r"error CS|error NU|Msg \d+|Level \d+|failed to solve|Error response|pool overlaps|invalid compose", line, re.I)]
        raise RuntimeError(f"{args[0]} {args[1]} ({result.returncode}) " + "\n".join(safe[-5:]))
    return result.stdout.strip()


def samples(output):
    return [json.loads(line[8:]) for line in output.splitlines() if line.startswith("PP_PERF ")]


def inject(path, target, replacement):
    source = path.read_text(encoding="utf-8-sig")
    require(source.count(target) == 1, f"Revisar punto de instrumentación {path.name}")
    path.write_text(source.replace(target, replacement), encoding="utf-8", newline="\n")


def copy_sources(directory):
    files = command("git", "-c", "core.quotepath=false", "ls-files", "--cached", "--others",
                    "--exclude-standard", "--", "src", ".dockerignore", "compose.yaml",
                    "docker/*.sh", "docker/mssql.conf")
    for name in files.splitlines():
        origin = ROOT / name
        if origin.is_file():
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(origin, target)
    shutil.copyfile(HERE / "compose.perf.yaml", directory / "compose.perf.yaml")
    instrument(directory)
    infra = directory / "src/Portal.Infrastructure"
    # El cliente cuenta bytes reales aun cuando el ERP no envía Content-Length.
    inject(infra / "Integrations/Erp/ErpSimulatorClient.cs", "token.ThrowIfCancellationRequested();",
           'token.ThrowIfCancellationRequested();\n            Console.WriteLine("PP_PERF " + '
           'JsonSerializer.Serialize(new { op = "catalog", bytes = body.BytesRead }));')


def instrument(directory):
    infra = directory / "src/Portal.Infrastructure"
    shutil.copyfile(HERE / "Probe.cs", infra / "PerfProbe.cs")
    program = directory / "src/Portal.Web/Program.cs"
    inject(program, "var app = builder.Build();", "PerfProbe.Start();\nvar app = builder.Build();")
    inject(program, "app.UseAuthentication();", """
app.Use(async (context, next) =>
{
    var route = context.Request.RouteValues;
    using var probe = PerfProbe.Measure($"{context.Request.Method} {route["controller"]}/{route["action"]}");
    await next();
});
app.UseAuthentication();""")
    inject(infra / "Synchronization/CatalogSyncService.cs", "var snapshot = await",
           'using var probe = PerfProbe.Measure("sync");\n        var snapshot = await')


def free_subnet():
    ids = command("docker", "network", "ls", "-q").split()
    networks = json.loads(command("docker", "network", "inspect", *ids))
    used = [ipaddress.ip_network(item["Subnet"]) for net in networks
            for item in net["IPAM"].get("Config") or [] if "Subnet" in item]
    for index in range(220, 255):
        subnet = ipaddress.ip_network(f"10.247.{index}.0/24")
        if not any(subnet.overlaps(existing) for existing in used):
            return str(subnet)
    raise RuntimeError("Sin subred de rendimiento libre")


class Lab:
    def __init__(self, run_id=None, cleaning=False):
        endpoint = json.loads(command("docker", "context", "inspect"))[0]["Endpoints"]["docker"]["Host"]
        require(all(host.startswith(("npipe:////./pipe/", "unix:///"))
                    for host in (endpoint, os.getenv("DOCKER_HOST", endpoint))), "Docker local requerido")
        self.id = run_id or uuid.uuid4().hex[:16]
        require(re.fullmatch("[0-9a-f]{16}", self.id), "Identificador no válido")
        self.project = "portalpedidos-perf-" + self.id
        self.path = Path(tempfile.gettempdir()).resolve() / self.project
        self.private = self.path / ".docker-local"
        self.manifest = self.path / "performance.json"
        self.reports = ROOT / "artifacts" / self.project
        self.network = self.project + "_default"
        self.volumes = [self.project + "_" + key for key in ("sql-data", "portal-keys")]
        self.compose = ["docker", "compose", "-p", self.project, "-f", "compose.yaml", "-f", "compose.perf.yaml"]
        self.env = {k: v for k, v in os.environ.items() if not k.startswith(("COMPOSE_", "PORTAL_", "PERF_"))}
        if run_id:
            require(self.path.resolve() == self.path and self.manifest.is_file(), "Laboratorio desconocido")
            self.meta = json.loads(self.manifest.read_text())
            require(self.meta["id"] == self.id, "Identidad del laboratorio inválida")
            require(cleaning or self.meta.get("size"), "Preparación incompleta. Utilice Clean.")
            if not cleaning:
                self.verify()
        else:
            self.meta = {"id": self.id}

    def dc(self, *args, **kwargs):
        return command(*self.compose, *args, cwd=self.path, env=self.env, **kwargs)

    def container(self, service):
        return f"{self.project}-{service}-1"

    def sql(self, statement, database="PortalPedidosDockerDemo"):
        output = command("docker", "exec", "-i", self.container("sql"), "bash", "-ec",
                         'export SQLCMDPASSWORD="$(cat /run/secrets/sql-password)"; '
                         'exec /opt/mssql-tools18/bin/sqlcmd -C -S localhost -U sa -I -b -r1 -y 0 -w 65535 -d "$1"',
                         "sqlcmd", database, stdin="SET NOCOUNT ON; SET XACT_ABORT ON;\n" + statement + "\n")
        return json.loads("".join(output.splitlines())) if output else None

    def verify(self, initializing=False, cleaning=False):
        def owned(labels):
            return (labels.get("com.docker.compose.project") == self.project and
                    labels.get("portalpedidos.performance") == self.id)

        for volume in json.loads(command("docker", "volume", "inspect", *self.volumes)):
            require(owned(volume["Labels"]) and volume["Name"] in self.volumes, "Volumen ajeno")
        network = json.loads(command("docker", "network", "inspect", self.network))[0]
        require(network["Internal"] and owned(network["Labels"]), "Red no aislada")
        services = ["sql"] if initializing else ["sql", "erp", "portal"]
        if cleaning:
            names = command("docker", "ps", "-a", "--format", "{{.Names}}",
                            "--filter", f"label=com.docker.compose.project={self.project}").split()
            services = [s for s in services if self.container(s) in names]
            require("sql" in services and len(names) == len(services), "Proyecto incompleto o en uso")
            require(all(item["Name"] in names for item in network["Containers"].values()),
                    "Hay otros servicios conectados a la red")
            for volume in self.volumes:
                users = command("docker", "ps", "-a", "--filter", f"volume={volume}",
                                "--format", "{{.Names}}").split()
                require(set(users) <= set(names), "Volumen compartido con otro proyecto")
            for app in ("portal", "erp"):
                image = json.loads(command("docker", "image", "inspect", f"{self.project}-{app}:local"))[0]
                labels = image["Config"]["Labels"] or {}
                require(labels.get("com.docker.compose.project") == self.project
                        and labels.get("com.docker.compose.service") == app, "Imagen ajena")
        containers = json.loads(command("docker", "inspect", *[self.container(s) for s in services]))
        for item, service in zip(containers, services, strict=True):
            require(owned(item["Config"]["Labels"]) and
                    item["Config"]["Labels"]["com.docker.compose.service"] == service and
                    list(item["NetworkSettings"]["Networks"]) == [self.network] and
                    not item["HostConfig"]["PortBindings"], "Servicio ajeno o publicado")
            volumes = {m["Name"] for m in item["Mounts"] if m["Type"] == "volume"}
            expected = {"sql": {self.volumes[0]}, "erp": set(), "portal": {self.volumes[1]}}
            require(volumes == expected[service], "Montajes inesperados")
        dbs = self.sql("SELECT name FROM sys.databases WHERE database_id>4 FOR JSON PATH", "master") or []
        require({row["name"] for row in dbs} == DATABASES, "Bases inesperadas")
        if not initializing:
            require(self.sql("SELECT CONVERT(varchar(16),value) id FROM sys.extended_properties "
                             "WHERE class=0 AND name='PortalPerformance' FOR JSON PATH") == [{"id": self.id}],
                    "Falta marca de base temporal")
        return services

    def prepare(self, size, seed):
        print("Proyecto", self.project, flush=True)
        self.path.mkdir(mode=0o700)
        self.reports.mkdir(parents=True)
        copy_sources(self.path)
        self.private.mkdir(mode=0o700)
        (self.path / ".env").write_text(
            f"COMPOSE_PROJECT_NAME={self.project}\nPERF_ID={self.id}\nPERF_SUBNET={free_subnet()}\n")
        config = json.loads(self.dc("config", "--format", "json"))
        require(config["name"] == self.project and not config["services"]["portal"].get("ports")
                and config["networks"]["default"]["internal"]
                and {v["name"] for v in config["volumes"].values()} == set(self.volumes), "Compose inesperado")
        for kind in ("volume", "network"):
            require(not command("docker", kind, "ls", "-q", "--filter", f"name={self.project}"),
                    "El proyecto ya tiene recursos")
        require(not command("docker", "ps", "-aq", "--filter", f"name={self.project}"), "Proyecto ya creado")
        self.dc("build", "erp", "portal", timeout=900)
        self.dc("run", "--rm", "--no-deps", "setup")
        self.dc("up", "-d", "--wait", "sql", timeout=240)
        for app in ("erp", "portal"):
            self.dc("run", "--rm", "--no-deps", app, "--demo-migrate")
        self.verify(initializing=True)
        self.sql(f"EXEC sys.sp_addextendedproperty @name=N'PortalPerformance', @value='{self.id}'")
        self.manifest.write_text(json.dumps(self.meta))
        self.dc("run", "--rm", "--no-deps", "-v", f"{self.private / 'seed-password'}:/run/secrets/seed-password:ro",
                "portal", "--seed-roles", "--seed-users")
        customers, products, orders = SIZES[size]
        params = (f"DECLARE @customers int={customers}, @products int={products}, "
                  f"@orders int={orders}, @seed int={seed}, @labId varchar(16)='{self.id}';\n")
        self.sql(params + (HERE / "data/catalog.sql").read_text(), "ErpSimulatorDockerDemo")
        self.dc("up", "-d", "--wait", "erp")
        syncs = []
        for _ in range(3):
            result = self.dc("run", "--rm", "--no-deps", "portal", "--sync-catalog")
            events = samples(result)
            sync = next(s for s in events if s["op"] == "sync")
            size_bytes = next(s["bytes"] for s in events if s["op"] == "catalog")
            state = self.sql("SELECT CurrentVersion version FROM CatalogSyncStates WHERE Id=1 FOR JSON PATH")
            require(state == [{"version": orders + 1}], "Versión de catálogo inesperada")
            syncs.append(dict(sync, version=state[0]["version"], bytes=size_bytes))
        self.sql(params + (HERE / "data/history.sql").read_text())
        self.dc("up", "-d", "--wait", "portal")
        self.meta.update(size=size, seed=seed, customers=customers, products=products, history=orders,
                         commit=command("git", "rev-parse", "HEAD"), syncs=syncs,
                         runtime=self.dc("exec", "-T", "portal", "dotnet", "--list-runtimes").splitlines(),
                         sql=self.sql("SELECT CONVERT(varchar,SERVERPROPERTY('ProductVersion')) build FOR JSON PATH")[0])
        self.manifest.write_text(json.dumps(self.meta))
        self.verify()
        (self.reports / "environment.json").write_text(json.dumps(self.meta, indent=2))
        print("Entorno preparado", self.id, flush=True)

    def clean(self):
        services = self.verify(cleaning=True)
        require(self.path.resolve() == self.path and self.path.name == self.project, "Ruta ajena")
        for service in reversed(services):
            command("docker", "rm", "-f", self.container(service))
        command("docker", "network", "rm", self.network)
        command("docker", "volume", "rm", *self.volumes)
        for app in ("portal", "erp"):
            command("docker", "image", "rm", f"{self.project}-{app}:local")
        shutil.rmtree(self.path)
        print("Laboratorio eliminado", self.id)

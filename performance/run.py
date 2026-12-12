"""Punto de entrada del ejecutor de Visual Studio y CI."""
import argparse
from pathlib import Path
import shutil
import sys

from lab import K6, Lab, SIZES, command, require
from measure import consistent, integrity, run

DEFAULTS = {"smoke": (4, 60), "baseline": (5, 60), "load": (50, 120),
            "stress": (100, 180), "spike": (25, 90), "soak": (5, 600)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", choices=["prepare", "test", "clean"], default="test")
    parser.add_argument("--profile", choices=DEFAULTS, default="smoke")
    parser.add_argument("--scenario", default="all", choices=[
        "all", "dashboard", "customers", "search", "inventory", "orders",
        "create", "edit", "submit", "outbox", "integration", "attention", "audit"])
    parser.add_argument("--size", choices=SIZES, default="small")
    parser.add_argument("--seed", type=int, default=2027)
    parser.add_argument("--id")
    parser.add_argument("--users", type=int)
    parser.add_argument("--seconds", type=int)
    parser.add_argument("--batch", type=int)
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--export", type=Path)
    parser.add_argument("--keep", action="store_true")
    parser.add_argument("--functional-only", action="store_true")
    parser.add_argument("--outage", action="store_true")
    args = parser.parse_args()
    if args.action == "clean":
        require(args.id, "Clean requiere RunId")
        Lab(args.id, cleaning=True).clean()
        return 0

    require(not (args.id and args.action == "prepare"), "Prepare siempre crea otro entorno")
    require(not args.functional_only or args.profile == "smoke", "FunctionalOnly requiere Smoke")
    require(1 <= args.seed <= 999999 and 1 <= args.repeat <= 5, "Semilla o repeticiones inválidas")
    users, seconds = DEFAULTS[args.profile]
    users, seconds = args.users or users, args.seconds or seconds
    require(1 <= users <= 100 and 15 <= seconds <= 3600, "Carga fuera de límites")
    batch = 0
    if args.scenario == "outbox":
        require(args.profile == "smoke", "Los lotes usan iteraciones fijas con perfil Smoke")
        batch = args.batch or 10
        require(1 <= batch <= 1000, "Lote fuera de límites")
        users = min(batch, users)
        seconds = args.seconds or max(60, batch)
    else:
        require(not args.batch and not args.outage, "Batch y Outage requieren Scenario Outbox")
    require(args.scenario != "all" or users >= 4, "All requiere cuatro sesiones para cubrir los roles")
    settings = dict(profile=args.profile, scenario=args.scenario, users=users, seconds=seconds, batch=batch)
    lab = Lab(args.id)
    if args.action == "test":
        command("docker", "run", "--rm", "--network", "none", K6, "version")
    if not args.id:
        lab.prepare(args.size, args.seed)
    print("Informes", lab.reports, flush=True)
    passed = True
    try:
        counts = integrity(lab, 0)
        require(consistent(counts) and counts["orders"] >= lab.meta["history"], "Datos inconsistentes")
        if args.action == "prepare":
            return 0
        if args.profile != "smoke":
            warm = dict(settings, profile="smoke", users=min(users, 5), seconds=60)
            warmup = run(lab, warm, label="warmup")
            require(warmup["functional"], "Fallo de calentamiento")
        for _ in range(args.repeat):
            report = run(lab, settings, args.outage)
            if args.functional_only:
                passed &= report["functional"]
            else:
                passed &= report["pass"]
            if not report["valid"] or report["failures"]:
                break
    finally:
        if args.export:
            destination = args.export.resolve() / lab.project
            destination.mkdir(parents=True, exist_ok=True)
            for file in lab.reports.glob("*.json"):
                shutil.copyfile(file, destination / file.name)
        if args.action == "test" and not args.keep and not args.id:
            lab.clean()
    return 0 if passed else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as error:
        sys.exit(str(error))

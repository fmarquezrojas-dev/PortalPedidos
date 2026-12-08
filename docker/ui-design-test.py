"""Comprueba el diseño en Chromium sobre una demo Docker con pedidos y auditoría."""
import argparse
import csv
import json
import subprocess
import uuid
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect

from capture_browser import chromium, login


ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "docs diseño nuevo" / "portalpedidos-ui" / "index.html"
TYPE = [".hero h1", ".hero p", ".list-heading h2", ".cell-main strong", ".secondary-line"]
BLOCKS = [".hero", ".stats", ".register", ".tablebox"]


def measure(page):
    page.evaluate("document.fonts.ready")
    return page.evaluate("""selectors => Object.fromEntries(selectors.map(selector => {
        const element = document.querySelector(selector);
        const style = getComputedStyle(element), rect = element.getBoundingClientRect();
        return [selector, {family: style.fontFamily, size: style.fontSize, weight: style.fontWeight,
            line: style.lineHeight, x: rect.x, y: rect.y, width: rect.width}];
    }))""", TYPE + BLOCKS)


def palette(page):
    return page.evaluate("""() => {
        const css = getComputedStyle(document.documentElement);
        return Object.fromEntries(['--bg', '--paper', '--text', '--muted', '--line', '--accent',
            '--mint', '--orange', '--error', '--fast', '--slide'].map(key => [key, css.getPropertyValue(key).trim()]));
    }""")


def shot(page, folder, name):
    page.mouse.move(0, 0)
    page.screenshot(path=folder / (name + ".png"), animations="disabled")


def open_detail(page, link):
    link.focus()
    position = page.evaluate("scrollY")
    url = page.url
    link.press("Enter")
    panel = page.get_by_role("dialog")
    expect(panel.locator("h2")).to_be_focused()
    return panel, (link, url, position)


def close_detail(page, previous):
    link, url, position = previous
    page.keyboard.press("Escape")
    expect(link).to_be_focused()
    assert page.url == url and page.evaluate("scrollY") == position


def audit(page, folder):
    page.goto("/Audit")
    reference = page.context.new_page()
    reference.goto(DESIGN.as_uri() + "#auditoria")
    report = {}
    for label, width, height in [("escritorio", 1440, 900), ("movil", 390, 844)]:
        for tab in (page, reference):
            tab.set_viewport_size({"width": width, "height": height})
        actual, target = measure(page), measure(reference)
        for selector in TYPE:
            for key in ("family", "size", "weight", "line"):
                assert actual[selector][key] == target[selector][key], (label, selector, key)
        for selector in BLOCKS:
            for key in ("x", "y", "width"):
                assert abs(actual[selector][key] - target[selector][key]) < 3, (label, selector, key)
        assert page.evaluate("document.fonts.check('650 16px \"DM Sans\"')")
        shot(page, folder, "auditoria-" + label)
        report[label] = {"portal": actual, "referencia": target}
    assert palette(page) == palette(reference)
    report["tema_claro"] = palette(page)
    mobile_link = page.locator(".record-link").last
    panel, previous = open_detail(page, mobile_link)
    assert previous[2] > 0, "El caso móvil requiere un evento fuera de la primera pantalla"
    close_detail(page, previous)
    page.locator("#sidebar-toggle").press("Enter")
    expect(page.locator(".rail-close")).to_be_focused()
    page.keyboard.press("Escape")
    expect(page.locator("#sidebar-toggle")).to_be_focused()
    assert page.locator("#sidebar-toggle").evaluate("el => getComputedStyle(el).outlineStyle != 'none'")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator("[data-theme-toggle]").click()
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-bs-theme", "dark")
    reference.locator("#theme").click()
    assert palette(page) == palette(reference)
    report["tema_noche"] = palette(page)
    reference.close()
    shot(page, folder, "auditoria-noche")
    page.set_viewport_size({"width": 390, "height": 844})
    shot(page, folder, "auditoria-movil-noche")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator("[data-theme-toggle]").click()

    filters = page.locator("[data-filters]")
    filters.press("Enter")
    panel = page.get_by_role("dialog")
    expect(panel.locator("h2")).to_be_focused()
    expect(panel).to_have_css("animation-name", "none")
    shot(page, folder, "auditoria-filtros")
    page.keyboard.press("Tab")
    expect(panel.get_by_role("searchbox")).to_be_focused()
    page.keyboard.press("Escape")
    expect(filters).to_be_focused()
    page.emulate_media(reduced_motion="no-preference")
    filters.press("Enter")
    expect(panel).to_have_css("animation-name", "slide")
    expect(panel).to_have_css("animation-duration", "0.21s")
    panel.get_by_role("button", name="Cerrar panel").click()
    expect(filters).to_be_focused()
    page.emulate_media(reduced_motion="reduce")
    report["animacion_panel"] = "210 ms, desactivada con movimiento reducido"
    link = page.locator(".record-link").last
    panel, previous = open_detail(page, link)
    def field(label):
        return panel.locator("dl").filter(has=page.get_by_text(label, exact=True)).locator("dd").inner_text()
    day = "-".join(reversed(field("Fecha y hora · Perú").split()[0].split("/")))
    action = panel.locator("h2").inner_text()
    actor, module, trace = field("Responsable"), field("Módulo"), field("Referencia de seguimiento")
    close_detail(page, previous)
    filters.click()
    for name in ("from", "to"):
        panel.locator(f"[name={name}]").fill(day)
    for name, label in [("module", module), ("responsible", actor), ("eventCode", action)]:
        panel.locator(f"[name={name}]").select_option(label=label)
    panel.locator("[name=correlationId]").fill(trace)
    panel.get_by_role("button", name="Aplicar filtros").click()
    expect(page.locator(".active-filter")).to_have_count(6)
    for term in (action, trace):
        page.locator("#search").fill(term)
        page.locator("#search").press("Enter")
        expect(page.locator(".record-link").first).to_have_text(action)
    panel, previous = open_detail(page, page.locator(".record-link").first)
    close_detail(page, previous)
    # El enlace de respaldo también conserva consulta y fila al navegar por documentos.
    initial = urlsplit(page.url)
    direct_link = page.locator(".record-link").first.get_attribute("href")
    assert page.goto(direct_link).status == 200
    page.get_by_role("link", name="Volver a auditoría").click()
    restored = urlsplit(page.url)
    assert (restored.path, restored.query) == (initial.path, initial.query)
    expect(page.locator("#" + restored.fragment)).to_contain_text(action)
    page.locator("#search").fill("sin-coincidencias-993381")
    page.locator("#search").press("Enter")
    expect(page.locator("#empty")).to_be_visible()
    page.locator("#empty a").click()
    page.get_by_role("link", name="Errores", exact=True).click()
    errors = page.locator("tbody .chip").all_text_contents()
    assert all(state == "Error" for state in errors)
    if errors:
        panel, previous = open_detail(page, page.locator(".record-link").first)
        shot(page, folder, "auditoria-detalle")
        close_detail(page, previous)
    else:
        page.get_by_role("link", name="Todos", exact=True).click()
        panel, previous = open_detail(page, page.locator(".record-link").first)
        shot(page, folder, "auditoria-detalle")
        close_detail(page, previous)
    report["eventos_en_pagina_de_errores"] = len(errors)
    page.goto("/Audit")
    filters.click()
    account = panel.locator("select[name=responsible] option[value^='account:']").first
    actor_label = account.inner_text()
    panel.locator("[name=responsible]").select_option(account.get_attribute("value"))
    panel.get_by_role("button", name="Aplicar filtros").click()
    people = page.locator("tbody .person > span:last-child").all_text_contents()
    assert people and all(person.strip() == actor_label for person in people)
    report["filtros_verificados"] = ["Desde", "Hasta", "Módulo", "Responsable", "Acción", "Seguimiento"]
    return report


def modules(page, folder):
    routes = ["/Dashboard", "/SearchAssistant", "/Orders", "/Customers", "/Catalog",
              "/CustomerPortfolio", "/Teams", "/Integration/Attention", "/Integration", "/Users",
              "/Roles", "/Orders/Create", "/Users/Create", "/Teams/Create", "/Home", "/Home/Privacy"]
    for path in routes:
        assert page.goto(path).status == 200, path
        expect(page.locator(".hero h1")).to_be_visible()
        for width, height in [(1440, 900), (390, 844)]:
            page.set_viewport_size({"width": width, "height": height})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (path, width)
            if path in ("/Orders", "/Customers", "/Catalog"):
                shot(page, folder, path[1:].lower() + "-" + str(width))
        page.set_viewport_size({"width": 1440, "height": 900})

    page.goto("/Customers")
    panel, previous = open_detail(page, page.locator(".record-link").first)
    expect(panel.get_by_role("link", name="Responsable comercial")).to_be_visible()
    close_detail(page, previous)
    page.set_viewport_size({"width": 390, "height": 844})
    for path, header in [("/CustomerPortfolio", "Asignación"), ("/Integration", "Integración"), ("/Roles", "Accesos")]:
        page.goto(path)
        page.locator("tbody a.details").first.scroll_into_view_if_needed()
        expect(page.get_by_role("columnheader", name=header, exact=True)).to_be_in_viewport()
        expect(page.locator("tbody a.details").first).to_be_in_viewport()
    role_link = page.locator(".record-link").first
    role_name = role_link.inner_text()
    panel, previous = open_detail(page, role_link)
    expect(panel.locator("h2")).to_have_text(role_name)
    expect(panel.get_by_text("Usuarios activos", exact=True)).to_be_visible()
    close_detail(page, previous)
    page.goto("/CustomerPortfolio")
    unassigned = page.locator(".stat-value").nth(2).inner_text()
    page.get_by_role("link", name="Sin asignar", exact=True).click()
    expect(page.locator(".list-heading .total-pill")).to_have_text(unassigned)
    expect(page.locator(".tabs [aria-current=page]")).to_have_text("Sin asignar")
    page.goto("/Integration")
    succeeded = page.locator(".stat-value").nth(1).inner_text()
    page.get_by_role("link", name="Integrado", exact=True).click()
    expect(page.locator(".list-heading .total-pill")).to_have_text(succeeded)
    page.goto("/Catalog")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.get_by_role("columnheader", name="Disponible", exact=True)).to_be_in_viewport()
    product_link = page.locator(".record-link").first
    panel, previous = open_detail(page, product_link)
    expect(panel.get_by_text("Lectura · Perú")).to_be_visible()
    expect(panel.get_by_text("Precio referencial sin impuestos")).to_be_visible()
    close_detail(page, previous)
    for value, label in [("OutOfStock", "Sin existencias"), ("NoReading", "Sin lectura"), ("Available", "Con existencias")]:
        page.get_by_role("link", name=label, exact=True).click()
        expect(page.locator(".tabs [aria-current=page]")).to_have_text(label)
        assert parse_qs(urlsplit(page.url).query)["availability"] == [value]
        stocks = page.locator("tbody .chip").all_text_contents()
        if value == "Available":
            assert stocks and all(float(stock.strip().replace(",", ".")) > 0 for stock in stocks)
        else:
            assert all(stock.strip() == label for stock in stocks)
    page.locator("#search").fill("sin-coincidencias-993381")
    page.locator("#search").press("Enter")
    expect(page.locator("#empty")).to_be_visible()
    page.get_by_role("link", name="Limpiar búsqueda", exact=True).click()
    expect(page.locator(".tabs [aria-current=page]")).to_have_text("Con existencias")
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto("/Orders")
    page.get_by_role("link", name="Confirmado", exact=True).click()
    expect(page.locator(".tabs [aria-current=page]")).to_have_text("Confirmado")
    for link in page.locator(".pages a").all():
        query = parse_qs(urlsplit(link.get_attribute("href")).query)
        assert query["status"] == ["Confirmed"]
    with page.expect_download() as download:
        page.get_by_role("link", name="Exportar resultados CSV").click()
    assert download.value.suggested_filename == "pedidos.csv"
    with Path(download.value.path()).open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream, delimiter=";"))
    assert rows and all(row["Estado"] == "Confirmado" for row in rows)
    assert page.locator(".record-link").first.inner_text() == "#" + rows[0]["Pedido"]
    page.locator(".record-link").first.click()
    expect(page.locator(".hero h1")).to_contain_text("Pedido #")
    print_url = page.locator('a[href*="/Orders/Print/"]').first.get_attribute("href")
    page.locator("[data-theme-toggle]").click()
    assert page.goto(print_url).status == 200
    expect(page.locator("h1")).to_be_visible()
    expect(page.locator("html")).to_have_attribute("data-bs-theme", "dark")
    expect(page.locator(".order-sheet")).to_have_css("background-color", "rgb(25, 36, 56)")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.get_by_role("button", name="Imprimir / Guardar PDF")).to_be_in_viewport()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    shot(page, folder, "pedido-resumen-movil-noche")
    page.emulate_media(media="print")
    expect(page.locator(".print-toolbar")).to_be_hidden()
    expect(page.locator(".order-sheet")).to_have_css("background-color", "rgb(255, 255, 255)")
    expect(page.locator(".total")).to_be_visible()
    page.emulate_media(media="screen")
    page.locator("[data-theme-toggle]").press("Enter")
    page.goto("/SearchAssistant")
    page.get_by_role("button", name="clientes activos", exact=True).click()
    page.get_by_role("link", name="Abrir resultados").click()
    assert urlsplit(page.url).path == "/Customers" and "isactive=true" in page.url.lower()
    for path in ["/Orders", "/Customers", "/Teams", "/Users", "/Roles", "/CustomerPortfolio",
                 "/Integration", "/Integration/Attention"]:
        page.goto(path)
        search = page.get_by_role("search").locator("input:not([type=hidden])")
        term = "2147483647" if search.get_attribute("type") == "number" else "sin-coincidencias-993381"
        search.fill(term)
        search.press("Enter")
        reset = page.locator("#empty").get_by_role("link", name="Limpiar búsqueda y filtros")
        expect(reset).to_be_visible()
        reset.press("Enter")
        assert urlsplit(page.url).path == path and not urlsplit(page.url).query, page.url
    return routes


def copy_and_cancel(page):
    # La prueba de cartera deja un pedido rechazado con líneas de catálogo vigentes.
    page.goto("/Orders?status=Rejected")
    page.locator(".record-link").first.click()
    original = page.url
    page.get_by_role("link", name="Crear copia como borrador").click()
    page.locator("#ConfirmCopy").check()
    page.get_by_role("button", name="Crear nuevo borrador").click()
    expect(page.locator("[aria-label='Estado del pedido']")).to_have_text("Borrador")
    copy_url = page.url
    assert original != copy_url
    page.get_by_role("link", name="Cancelar borrador").click()
    page.locator("#Reason").fill("Cierre del borrador creado por la prueba de diseño")
    page.locator("#ConfirmCancellation").check()
    page.get_by_role("button", name="Cancelar definitivamente").click()
    expect(page.locator("[aria-label='Estado del pedido']")).to_have_text("Cancelado")
    assert page.url == copy_url
    page.goto(original)
    expect(page.locator("[aria-label='Estado del pedido']")).to_have_text("Rechazado")


def account_and_fallback(browser, demo, session):
    with browser.new_context(base_url=demo.BASE, viewport={"width": 390, "height": 844}) as guest:
        page = guest.new_page()
        assert page.goto("/Account/Login").status == 200
        expect(page.get_by_role("heading", level=1)).to_have_text("Iniciar sesión")
        page.get_by_role("button", name="Mostrar contraseña").press("Enter")
        expect(page.locator("#Password")).to_have_attribute("type", "text")
        page.get_by_role("button", name="Ocultar contraseña").press("Enter")
        expect(page.locator("#Password")).to_have_attribute("type", "password")
        page.locator("[data-theme-toggle]").press("Enter")
        for path, status in [("/Home/Privacy", 200), ("/Account/AccessDenied", 403), ("/Home/Error", 200)]:
            assert page.goto(path).status == status
            expect(page.locator("html")).to_have_attribute("data-bs-theme", "dark")
            expect(page.get_by_role("heading", level=1)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path

    with browser.new_context(base_url=demo.BASE, java_script_enabled=False,
                             storage_state=session.context.storage_state()) as plain:
        page = plain.new_page()
        page.goto("/Audit")
        page.locator("[data-filters]").click()
        expect(page.locator("#advanced")).to_be_visible()
        page.locator("#advanced [name=responsible]").select_option("System")
        page.get_by_role("button", name="Aplicar filtros").click()
        page.locator(".record-link").first.click()
        page.get_by_role("link", name="Volver a auditoría").click()
        expect(page.locator("#applied")).to_contain_text("Proceso automático")
        expect(page.locator("tr:target")).to_contain_text("Proceso automático")
    return ["Acceso móvil", "Cambio de tema y contraseña visible", "Privacidad, 403 y error",
            "Filtros, detalle y regreso al evento con JavaScript desactivado"]


def verify_professional_profile(page, account, team_url, email, password):
    """La cuenta sintética conserva su equipo, su sesión y sus permisos al cambiarle el cargo."""
    origin = urlsplit(account)
    browser = page.context.browser
    seller_context = browser.new_context(base_url=f"{origin.scheme}://{origin.netloc}")
    try:
        seller = seller_context.new_page()
        seller.goto("/Account/Login")
        seller.locator("#Email").fill(email)
        seller.locator("#Password").fill(password)
        seller.locator("form button[type=submit]").click()
        assert seller.goto(team_url).status == 200
        assert seller.goto("/Users").status == 403
        page.goto(account)
        profile = page.locator("section[aria-labelledby=profile-title]")
        expect(profile.get_by_role("link")).to_have_attribute("href", urlsplit(team_url).path)
        expect(profile.get_by_text("Sin cargo asignado", exact=True)).to_be_visible()
        profile.get_by_text("Asignar cargo", exact=True).click()
        options = profile.locator("input[name=selection]")
        expect(options).to_have_count(13)
        assert len(set(options.evaluate_all("items => items.map(item => item.value)"))) == 13
        titles = profile.locator("label[for^=position-] strong").all_text_contents()
        directory = page.context.new_page()
        try:
            assert directory.goto("/Roles/Positions").status == 200
            listed = directory.locator(".position-directory tbody th").evaluate_all(
                "cells => cells.map(cell => cell.firstChild.textContent.trim())")
            assert len(set(titles)) == 13 and sorted(titles) == sorted(listed)
        finally:
            directory.close()
        profile.get_by_label("Arquitecto de soluciones", exact=False).check()
        profile.get_by_role("button", name="Guardar cargo").click()
        expect(profile.get_by_text("Finalizar asignación de Arquitecto de soluciones")).to_be_visible()
        page.reload()
        expect(profile.locator("p").first).to_contain_text("Arquitecto de soluciones")
        expect(profile.locator("p").first).to_contain_text("Preventa e ingeniería de soluciones")
        expect(profile.locator("p").nth(1)).to_contain_text("requisitos técnicos")
        expect(page.get_by_label("Vendedor", exact=True)).to_be_checked()
        expect(page.get_by_label("Administrador", exact=True)).not_to_be_checked()
        assert seller.goto(team_url).status == 200
        expect(seller.get_by_role("row").filter(has_text=email)).to_contain_text("Arquitecto de soluciones")
        assert seller.goto("/Teams/Create").status == 403
        assert seller.goto("/Users").status == 403
    finally:
        seller_context.close()


def administration(page):
    suffix = uuid.uuid4().hex[:8]
    email = f"ui-{suffix}@portal.test"
    team = "UI-" + suffix.upper()
    page.goto("/Users/Create")
    page.locator("#Email").fill(email)
    password = "Ui!" + uuid.uuid4().hex + "7"
    for field in ["#Password", "#ConfirmPassword"]:
        page.locator(field).fill(password)
    page.get_by_label("Vendedor", exact=True).check()
    page.locator("#IsActive").check()
    page.locator("#Reason").fill("Alta de cuenta sintética para validar el portal")
    page.get_by_role("button", name="Crear cuenta").click()
    expect(page.locator(".hero h1")).to_have_text("Administrar usuario")
    account = page.url

    page.goto("/Teams/Create")
    page.locator("#Code").fill(team)
    page.locator("#Name").fill(team)
    page.locator("#SupervisorEmail").fill("admin@portal.test")
    page.locator("#ConfirmSupervisorAssignment").check()
    page.get_by_role("button", name="Crear equipo", exact=True).click()
    expect(page.locator(".hero h1")).to_have_text(team)
    page.locator("#seller-email").fill(email)
    page.get_by_role("button", name="Incorporar", exact=True).click()
    team_url = page.url
    verify_professional_profile(page, account, team_url, email, password)
    page.goto(team_url)
    member = page.get_by_role("row").filter(has_text=email)
    member.get_by_label("Confirmo el retiro").check()
    member.get_by_role("button", name="Retirar del equipo").click()
    expect(page.get_by_role("button", name="Retirar del equipo")).to_have_count(0)
    expect(page.locator("tbody")).to_contain_text(email)
    page.goto("/Teams")
    page.locator("#search").fill(team)
    page.locator("#search").press("Enter")
    page.set_viewport_size({"width": 390, "height": 844})
    expect(page.get_by_role("cell", name="Activo", exact=True)).to_be_in_viewport()
    page.get_by_role("link", name="Ver equipo " + team).click()
    expect(page.locator(".hero h1")).to_have_text(team)

    page.goto(account)
    page.locator("#IsActive").uncheck()
    page.locator("#Reason").fill("Fin de la comprobación de accesos")
    page.get_by_role("button", name="Guardar accesos").click()
    expect(page.locator(".alert-success")).to_be_visible()
    page.goto("/Users?isActive=false&search=" + email)
    expect(page.get_by_role("cell", name="Inactivo", exact=True)).to_be_in_viewport()
    page.goto("/Roles?search=Vendedor")
    expect(page.locator("tbody tr")).to_have_count(1)
    expect(page.locator("tbody tr")).to_contain_text("Vendedor")
    copy_and_cancel(page)
    return ["Alta y edición de usuario", "Alta y consulta de equipo", "Incorporación y retiro de vendedor",
            "Búsqueda de cuentas inactivas y roles", "Copia de pedido rechazado y cancelación del nuevo borrador"]


def commercial_portfolios(browser, demo, failures):
    routes = []
    for role, path in [("vendedor", "/MyPortfolio"), ("supervisor1", "/TeamPortfolio")]:
        page = login(browser, demo, role, failures)
        page.set_viewport_size({"width": 390, "height": 844})
        page.goto(path + "?search=TC02&filter=Holder")
        first = page.locator("tbody .record-link").all_text_contents()
        assert len(first) == 20
        page.get_by_role("link", name="Página siguiente").press("Enter")
        query = parse_qs(urlsplit(page.url).query)
        assert urlsplit(page.url).path == path and query["page"] == ["2"]
        assert query["search"] == ["TC02"] and query["filter"] == ["Holder"]
        remaining = page.locator("tbody .record-link").all_text_contents()
        assert remaining and set(first).isdisjoint(remaining)
        page.locator("tbody .record-link").first.press("Enter")
        expect(page.locator(".hero h1")).to_contain_text(remaining[0])
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link", name="Volver a la cartera").click()
        expect(page.locator(".hero h1")).to_be_visible()
        page.context.close()
        routes.append(path)
    return routes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--demo", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path, default=ROOT / "artifacts" / "redesign")
    parser.add_argument("--admin-actions", action="store_true",
                        help="Comprueba administración, copia y cancelación en una copia de Test-Capture -Portfolio")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    compose = ["docker", "compose", "--project-directory", str(args.demo.resolve())]
    def run(command, data=None):
        return subprocess.run(command, input=data, text=True, capture_output=True, check=True).stdout
    address = run(compose + ["port", "portal", "8443"]).strip()
    assert address.startswith("127.0.0.1:"), address
    demo = SimpleNamespace(COMPOSE=compose, process=run, BASE="https://localhost:" + address.split(":")[1],
                           PRIVATE=args.demo / ".docker-local")
    if args.admin_actions:
        project = json.loads(run(compose + ["config", "--format", "json"]))["name"]
        if not project.startswith("portalpedidos-capture-") or project != args.demo.resolve().name:
            parser.error("--admin-actions requiere la copia privada de Test-Capture")
    failures = []
    with chromium(demo) as browser:
        page = login(browser, demo, "admin", failures)
        page.emulate_media(reduced_motion="reduce")
        report = {"auditoria": audit(page, args.output), "rutas": modules(page, args.output)}
        report["acceso_y_navegacion"] = account_and_fallback(browser, demo, page)
        if args.admin_actions:
            report["administracion"] = administration(page)
            report["carteras_por_rol"] = commercial_portfolios(browser, demo, failures)
    assert not failures, failures
    (args.output / "verificacion-ui.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Auditoría y las rutas del portal verificadas.")

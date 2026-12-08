(() => {
    "use strict";
    const dialog = document.getElementById("drawer");
    if (!dialog || typeof dialog.showModal !== "function") return;
    const content = dialog.querySelector("[data-event-content]");
    const filters = document.getElementById("advanced");
    const label = dialog.querySelector("[data-panel-label]");
    let trigger;
    let request;
    let inlineDetail;

    function open(link, title) {
        trigger = link;
        label.textContent = title;
        dialog.querySelector("[data-filter-icon]").hidden = !link.hasAttribute("data-filters");
        dialog.querySelector("[data-detail-icon]").hidden = link.hasAttribute("data-filters");
        dialog.showModal();
        document.body.classList.add("modal-open");
        dialog.scrollTop = 0;
    }

    document.querySelector("[data-filters]")?.addEventListener("click", event => {
        event.preventDefault();
        filters.querySelector("form").reset();
        const search = document.getElementById("search");
        filters.querySelector("form").elements.namedItem(search.name).value = search.value;
        content.hidden = true;
        dialog.append(filters);
        open(event.currentTarget, "Consulta del portal");
        filters.querySelector("[data-panel-heading]").focus({ preventScroll: true });
    });

    document.querySelectorAll("[data-event]").forEach(link => link.addEventListener("click", async event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        content.hidden = false;
        content.textContent = "Cargando evento…";
        open(link, "Detalle del registro");
        const controller = new AbortController();
        request = controller;
        try {
            const url = new URL(link.href);
            url.searchParams.set("panel", "1");
            const response = await fetch(url, { signal: controller.signal });
            if (!response.ok || response.redirected) throw new Error();
            const html = await response.text();
            if (controller.signal.aborted) return;
            content.innerHTML = html;
            content.querySelector("[data-panel-heading]").focus({ preventScroll: true });
        } catch {
            if (controller.signal.aborted) return;
            const fallback = document.createElement("a");
            fallback.href = link.href;
            fallback.textContent = "Abrir el detalle del evento";
            content.replaceChildren("No se pudo cargar el detalle. ", fallback);
            fallback.focus();
        }
    }));

    document.querySelectorAll("[data-local-detail]").forEach(link => link.addEventListener("click", event => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        const detail = document.getElementById(link.hash.slice(1));
        if (!detail) return;
        event.preventDefault();
        inlineDetail = detail;
        content.hidden = true;
        dialog.append(detail);
        open(link, "Detalle del registro");
        detail.querySelector("[data-panel-heading]").focus({ preventScroll: true });
    }));

    dialog.querySelector("[data-close-panel]").addEventListener("click", () => dialog.close());
    dialog.addEventListener("click", event => {
        if (event.target === dialog && event.clientX < dialog.getBoundingClientRect().left) dialog.close();
    });
    dialog.addEventListener("close", () => {
        request?.abort();
        if (dialog.contains(filters)) dialog.before(filters);
        if (inlineDetail) {
            dialog.before(inlineDetail);
            inlineDetail = null;
        }
        content.replaceChildren();
        document.body.classList.remove("modal-open");
        trigger?.focus({ preventScroll: true });
    });
})();

// Sonda local inyectada por Playwright, sin cambios en el portal.
(() => {
    const clock = () => performance.timeOrigin + performance.now();
    const key = 'portal-navigation-probe';
    const tasks = [];
    if (PerformanceObserver.supportedEntryTypes.includes('longtask')) {
        new PerformanceObserver(list => tasks.push(...list.getEntries()))
            .observe({type: 'longtask', buffered: true});
    }
    function observe(spec) {
        function frame() {
            if (document.readyState === 'loading' || !spec.paths.includes(location.pathname)
                || (spec.document && performance.timeOrigin === spec.origin)) {
                requestAnimationFrame(frame);
                return;
            }
            const target = document.querySelector(spec.ready);
            if (!target || !target.checkVisibility() || target.matches(':disabled')
                || (spec.focus && target !== document.activeElement)) {
                requestAnimationFrame(frame);
                return;
            }
            // Deja pasar una pintura del contenido que ya tiene su control habilitado.
            requestAnimationFrame(() => {
                const end = clock();
                window.probeResult = {start: spec.start, readyMs: end - spec.start,
                    longTasks: tasks.filter(e => performance.timeOrigin + e.startTime + e.duration >= spec.start
                        && performance.timeOrigin + e.startTime <= end).map(e => e.duration)};
                sessionStorage.removeItem(key);
            });
        }
        requestAnimationFrame(frame);
    }
    window.armNavigationProbe = spec => {
        window.probeResult = null;
        const eventName = spec.escape ? 'keydown' : 'click';
        window.addEventListener(eventName, () => {
            spec.start = clock();
            spec.origin = performance.timeOrigin;
            if (spec.document) sessionStorage.setItem(key, JSON.stringify(spec));
            else observe(spec);
        }, {capture: true, once: true});
    };
    const pending = sessionStorage.getItem(key);
    if (pending) observe(JSON.parse(pending));
})();

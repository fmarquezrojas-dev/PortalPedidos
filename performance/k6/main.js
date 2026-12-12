import { sleep } from 'k6';
import { options, scenario } from './config.js';
import { login, get } from './session.js';
import { listOrders, monitor, capture } from './orders.js';

export { options };

function alias() {
    if (scenario === 'audit') return 'admin';
    if (['attention', 'integration'].includes(scenario)) return 'operador';
    if (scenario !== 'all') return __VU % 2 ? 'vendedor' : 'vendedor2';
    return ['vendedor', 'jefe1', 'operador', 'admin', 'vendedor2', 'vendedor', 'jefe2', 'vendedor2'][(__VU - 1) % 8];
}

export default function () {
    const user = alias();
    login(user);
    const all = scenario === 'all';
    if (all || scenario === 'dashboard') get('/Dashboard', 'dashboard', 'Panorama comercial');
    if (scenario === 'customers' || (all && user !== 'operador'))
        get('/Customers', 'customers', 'PC000');
    if (scenario === 'inventory' || (all && user.startsWith('vendedor')))
        get('/Catalog', 'inventory', 'PP000');
    if (all || scenario === 'orders') listOrders();
    if (scenario === 'integration' || (all && user === 'operador')) monitor();
    if (scenario === 'attention' || (all && user === 'operador'))
        get('/Integration/Attention', 'attention', 'Operaciones abiertas');
    if (scenario === 'audit' || (all && user === 'admin')) get('/Audit', 'audit', 'data-event');
    if (all && user.startsWith('vendedor')) capture(__ITER % 4 === 0 ? 'submit' : 'search');
    if (['search', 'create', 'edit', 'submit', 'outbox'].includes(scenario)) capture(scenario);
    if (!Number(__ENV.BATCH) && __ENV.PROFILE !== 'smoke') sleep(1);
}

export function handleSummary(data) {
    const metrics = {};
    for (const [key, item] of Object.entries(data.metrics)) {
        if (key.endsWith('_ms') || ['operations', 'business_conflicts', 'unexpected', 'checks', 'http_reqs',
            'http_req_failed', 'http_req_duration', 'iterations', 'vus', 'vus_max'].includes(key))
            metrics[key] = item;
    }
    return { stdout: 'PP_K6 ' + JSON.stringify({ metrics, durationMs: data.state.testRunDurationMs }) + '\n' };
}

import http from 'k6/http';
import exec from 'k6/execution';
import { check, fail } from 'k6';
import { Counter, Rate, Trend } from 'k6/metrics';

const origin = 'https://portal:8443';
const password = open('/run/seed-password').trim();
const unexpected = new Rate('unexpected');
const operations = new Counter('operations');
const conflicts = new Counter('business_conflicts');
const trends = {};
const phases = ['spike', 'soak'].includes(__ENV.PROFILE)
    ? ['start', 'middle', 'end'].map(phase => new Trend('phase_' + phase + '_ms', true)) : [];
for (const name of ['login', 'dashboard', 'customers', 'searchCustomers', 'searchProducts',
    'inventory', 'orders', 'detail', 'create', 'edit', 'submit', 'integration', 'attention', 'audit']) {
    trends[name] = new Trend(name + '_ms', true);
}

export function validate(ok, name, status, request = false) {
    const passed = check(ok, { [name]: result => Boolean(result) });
    if (request || !passed) unexpected.add(!passed);
    if (!passed) fail(name + ' HTTP ' + status);
}

export function success(name, ms) {
    trends[name].add(ms);
    if (phases.length && name !== 'login') {
        const fraction = exec.instance.currentTestRunDuration / (Number(__ENV.SECONDS) * 1000);
        phases[Math.min(2, Math.floor(fraction * 3))].add(ms);
    }
    operations.add(1);
}

export function get(path, name, marker, measured = true) {
    const res = http.get(origin + path, { tags: { name }, timeout: '12s' });
    validate(res.status === 200 && res.body.includes(marker) && (name === 'loginForm' || !res.body.includes('id="Password"')),
        name, res.status, true);
    if (measured) success(name, res.timings.duration);
    return res;
}

export function fields(res, names) {
    const doc = res.html();
    const data = {};
    for (const name of [...names, '__RequestVerificationToken']) {
        data[name] = doc.find('input[name="' + name + '"]').first().attr('value');
        validate(data[name], 'form_' + name, res.status);
    }
    return data;
}

export function post(path, name, data, target) {
    const res = http.post(origin + path, data, { tags: { name }, timeout: '12s',
        responseCallback: http.expectedStatuses(302, 409, 200) });
    if (name !== 'login' && ((res.status === 409 && res.body.includes('validation-summary-errors')) ||
        (res.status === 200 && res.html().text().includes('catálogo cambió mientras')))) {
        conflicts.add(1);
        unexpected.add(false);
        return false;
    }
    validate(res.status === 302 && (res.headers.Location || '').toLowerCase() === target.toLowerCase(),
        name, res.status, true);
    success(name, res.timings.duration);
    return true;
}

let signedIn = false;
export function login(alias) {
    if (signedIn) return;
    const form = get('/Account/Login', 'loginForm', 'name="Password"', false);
    post('/Account/Login', 'login', { ...fields(form, []), Email: alias + '@portal.test', Password: password }, '/');
    get('/', 'home', 'Mi espacio comercial', false);
    signedIn = true;
}

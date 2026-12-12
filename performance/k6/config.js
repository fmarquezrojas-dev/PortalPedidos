const profile = __ENV.PROFILE;
export const scenario = __ENV.SCENARIO;
const vus = Number(__ENV.USERS);
const duration = Number(__ENV.SECONDS);
const batch = Number(__ENV.BATCH);

function ramp(targets) {
    const seconds = Math.floor(duration / targets.length);
    const stages = targets.flatMap((target, i) => [
        { target, duration: '1s' },
        { target, duration: (seconds - 1 + (i === targets.length - 1 ? duration % targets.length : 0)) + 's' },
    ]);
    return { executor: 'ramping-vus', startVUs: 1, stages, gracefulRampDown: '10s' };
}

function workload() {
    if (batch) return { executor: 'shared-iterations', vus, iterations: batch, maxDuration: duration + 's' };
    if (profile === 'smoke') return { executor: 'per-vu-iterations', vus, iterations: 1, maxDuration: duration + 's' };
    if (profile === 'load' || profile === 'stress') {
        const steps = [5, 10, 25, 50, 75].filter(n => n < vus);
        return ramp([...steps, vus]);
    }
    if (profile === 'spike') return ramp([Math.min(4, vus), vus, Math.min(4, vus)]);
    return { executor: 'constant-vus', vus, duration: duration + 's' };
}

const objectives = {
    searchCustomers: 500, searchProducts: 500, customers: 800, inventory: 800,
    orders: 800, detail: 800, create: 1000, edit: 1000, submit: 1500,
};
const thresholds = {
    unexpected: ['rate<0.01', { threshold: 'rate<0.1', abortOnFail: true, delayAbortEval: '10s' }],
    operations: ['count>0'],
};
for (const [name, limit] of Object.entries(objectives))
    thresholds[name + '_ms'] = ['p(95)<' + limit];

export const options = {
    scenarios: { business: { ...workload(), gracefulStop: '15s' } },
    maxRedirects: 0,
    noCookiesReset: true,
    summaryTrendStats: ['avg', 'med', 'p(90)', 'p(95)', 'p(99)', 'max', 'count'],
    thresholds,
    systemTags: ['method', 'name', 'status', 'scenario', 'expected_response'],
};

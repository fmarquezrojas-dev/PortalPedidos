"""Resume las rondas, sin mezclar percentiles ni tomar datos de otra máquina."""
from laboratorio import OUT, ROOT, write
import csv, json, re, statistics, sys
from measure import consistent

def read(name):
    return json.loads((OUT/(name+'.json')).read_text(encoding='utf8'))

def mixed_summary(project):
    """Solo acepta una serie completa del perfil de referencia, sin mezclar reinicios."""
    assert re.fullmatch('portalpedidos-perf-[0-9a-f]{16}', project)
    folder = ROOT/'artifacts'/project
    meta = json.loads((folder/'environment.json').read_text(encoding='utf8'))
    assert project.endswith(meta['id']) and meta['size'] == 'small' and meta['seed'] == 2027
    files = sorted(folder.glob('*-all.json'))
    assert len(files) == 4 and 'warmup-smoke' in files[0].name, 'Se requiere un calentamiento y tres rondas'
    initial = meta['history']
    rounds = []
    for i, path in enumerate(files):
        r = json.loads(path.read_text(encoding='utf8'))
        assert r['project'] == project and not r['outage']
        assert r['settings'] == dict(profile='baseline' if i else 'smoke', scenario='all',
                                     users=5, seconds=60, batch=0)
        assert r['before']['orders'] == initial and consistent(r['before'])
        after = r['after']
        assert r['valid'] and consistent(after) and not r['queue'][-1]['pending']
        assert r['pass'] and r['functional'] and not r['missed'] and not r['failures']
        assert after['created'] == after['confirmed'] == after['orders'] - initial > 0
        initial = after['orders']
        metrics = {k:v['values'] for k,v in r['k6']['metrics'].items()}
        p95 = {k[:-3]: round(v['p(95)'], 3) for k,v in sorted(metrics.items()) if k.endswith('_ms')}
        rounds.append(dict(round=i, utc=r['utc'], requests=metrics['http_reqs']['count'],
            checks=metrics['checks']['passes'], failed=metrics['checks']['fails'],
            unexpected=metrics['unexpected']['passes'], unexpectedRate=metrics['unexpected']['rate'],
            httpFailureRate=metrics['http_req_failed']['rate'], missed=r['missed'], exit=r['exitK6'],
            conflicts=metrics.get('business_conflicts', {}).get('count', 0),
            maxClockOffsetMs=max((abs(v['guestOffsetMs']) for v in r['resources']), default=None),
            p95ms=p95, decisionP95ms=r['outbox']['totalMs']['p95'],
            waitP95ms=r['outbox']['claimMs']['p95'], attemptP95ms=r['outbox']['attemptMs']['p95'],
            retries=r['outbox']['retries'], integrity=after))
    write('mixto', dict(history=meta['history'], seed=meta['seed'], settings=r['settings'],
                        warmup=rounds[0], rounds=rounds[1:]))

def capture_summary(stage,folder):
    def load(pattern):
        path,=list((ROOT/'artifacts'/folder).glob(pattern+'.json'))
        return json.loads(path.read_text(encoding='utf8'))
    a=load('capture-after')
    b=load('capture-browser')
    c=load('capture-lost-response')
    o=load('capture-operational')
    p=load('capture-portfolio')
    f=load('functional-report-*')
    write(stage+'-captura',dict(anonymousChecks=len(f['passed']),errors=len(f['failed']),browser=b['chromium'],
        search=a['search'],conflict=b['conflict'],operator=b['operatorAccess'],
        lostResponse={k:c[k] for k in ('totalsBefore','totalsAfter','stockBefore','stockAfter','sellerStates','observedUncertain')},
        operational={k:o[k] for k in ('catalogStates','failedReadStatus','sellerAccess','operatorAccess')},
        portfolio={k:{x:y for x,y in p[k].items() if x!='order'} for k in ('revocation','expiry')},
        reservation=p['reservation']))

def summarize():
    perf=[]
    sync=[]
    totals={}
    for stage in ['antes','despues']:
        totals[stage]={}
        for profile in ('base','compacto'):
            reports=[read(f'{stage}-{profile}-k6-{i}') for i in range(4)]
            assert [r['round'] for r in reports]==[0,1,2,3]
            mt=[r['metrics'] for r in reports[1:]]
            resources=[v for r in reports[1:] for v in r['resources']]
            totals[stage][profile]=dict(requests=sum(i['http_reqs']['count'] for i in mt),
                checks=sum(i['checks']['passes'] for i in mt),failed=sum(i['checks']['fails'] for i in mt),
                maxRate=max(i['http_req_failed']['rate'] for i in mt),
                exits=[r['exit'] for r in reports],samples=len(resources),
                bytes=sum(i['data_received']['count'] for i in mt),
                maxOffsetMs=max(abs(v['guestOffsetMs']) for v in resources),
                usage={s:dict(cpuMedian=round(statistics.median(x[s]['cpu'] for x in resources),2),
                    maxMiB=max(x[s]['MiB'] for x in resources)) for s in ('portal','sql','erp')})
            for i,r in enumerate(mt,1):
                for key in sorted(r):
                    if key.startswith('ms_'):
                        perf.append([stage,profile,i,key[3:],r[key]['count'],round(r[key]['p(95)'],3)])
            runs=read(stage+'-repeticiones') if profile=='base' else read(stage+'-grande')['repeat']
            for i,row in enumerate(runs,1):
                probes={p['op']:p for p in row['probes']}
                e=probes['sync']
                u=row['updated']
                sync.append([stage,profile,i,probes['catalog']['bytes'],u['clients'],u['products'],u['inventory'],
                    e['Saved'],e['Commands'],round(e['ms'],2),row['processMs'],round(e['SqlMs'],2)])
        for n,x in read(stage+'-lineas').items():
            for i,r in enumerate(x['rounds'],1):
                perf.append([stage,'base',i,'edit'+n,r['count'],r['p95']])
        for row in read(stage+'-escrituras')[1:]:
            for kind in ('saveAndDetails','queueAndDetails','decision'):
                perf.append([stage,'base',row['round'],kind,row[kind]['count'],row[kind]['p95']])
    write('recursos',totals)
    for name,headers,rows in [('p95','fase perfil ronda operacion n p95ms',perf),
        ('sync','fase perfil ronda bytes clientes productos inventario guardadas comandos servicioMs procesoMs sqlMs',sync)]:
        with (OUT/(name+'.csv')).open('w',encoding='utf8',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow(headers.split())
            w.writerows(rows)
if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='mixto': mixed_summary(sys.argv[2])
    elif len(sys.argv)==3: capture_summary(*sys.argv[1:])
    else: summarize()

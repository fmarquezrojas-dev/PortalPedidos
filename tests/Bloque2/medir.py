"""Comparación repetible. Cada lote deja su JSON, incluso si k6 no cumple sus metas."""
from casos import *
from measure import stats, resource_sample
from types import SimpleNamespace

def k6(stage,size):
    host=SimpleNamespace(container=lambda svc: lab.name+'-'+svc+'-1')
    for r in range(4):
        profile='base' if r else 'smoke'
        start=time.monotonic()
        args=['docker','run','--rm','--network',lab.name+'_default','--user','1654:1654','--read-only','--cap-drop=ALL',
            '--memory','768m','-e','SSL_CERT_FILE=/run/ca.crt','-v',f"{ROOT/'tests/Bloque2'}:/b2:ro",
            '-v',f"{d.PRIVATE/'ca.crt'}:/run/ca.crt:ro",'-v',f"{d.PRIVATE/'seed-password'}:/run/seed-password:ro",
            K6,'run','--quiet','--no-usage-report','--address=','-e','PROFILE='+profile,'/b2/lecturas.js']
        p=subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        resources=[]
        while p.poll() is None:
            resources.append(resource_sample(host,time.monotonic()-start))
            time.sleep(.4)
        stdout,stderr=p.communicate()
        rows=[json.loads(line[3:]) for line in stdout.decode().splitlines() if line.startswith('B2 ')]
        assert rows,(p.returncode,stderr.decode()[-300:])
        result=dict(profile=profile,round=r,exit=p.returncode,metrics=rows[0],resources=resources)
        write(f'{stage}-{size}-k6-{r}',result)
        print(stage,size,r,p.returncode,rows[0]['http_reqs'],flush=True)
        assert rows[0]['iterations']['count']==(75 if r else 3)

def lines(stage):
    s=session()
    reports={}
    for n in (1,20,100):
        fields=data(s,[('TP%04d'%i,1) for i in range(100,100+n)])
        oid=save(s,fields)
        path='/Orders/Edit/'+oid
        form(s,path)
        def count():
            return [p['Commands'] for p in samples(command(*d.COMPOSE,'logs','--no-log-prefix','portal'))
                if p['op']=='GET Orders/Edit']
        before=len(count())
        rounds=[]
        for r in range(3):
            latencies=[]
            for _ in range(10):
                start=time.perf_counter()
                code,url,body=s.request(path)
                latencies.append(1000*(time.perf_counter()-start))
                assert code==200 and f'Lines[{n-1}].Quantity' in body
            rounds.append(stats(latencies))
        commands=count()[before:]
        assert len(commands)==30,len(commands)
        reports[n]=dict(bytes=len(body.encode()),commands=stats(commands),rounds=rounds,
            postBytes=len(d.urllib.parse.urlencode(fields).encode()))
        write(stage+'-lineas',reports)
        print(n,reports[n]['commands'],flush=True)

def writes(stage):
    results=[]
    for r in range(4):
        sync()
        s=session()
        a,b,ids=[],[],[]
        for _ in range(10 if r else 1):
            fields=data(s,[('TP0050',1)])
            t=time.perf_counter()
            oid=save(s,fields)
            a.append((time.perf_counter()-t)*1000)
            post=submission(s,oid)
            t=time.perf_counter()
            assert '/Orders/Details/' in submit(s,oid,post)[1]
            b.append((time.perf_counter()-t)*1000)
            ids.append("'"+oid+"'")
        for _ in range(90):
            rows=d.sql(f"""SELECT DATEDIFF(ms,m.CreatedAtUtc,m.CompletedAtUtc) ms FROM OutboxMessages m
                JOIN SalesOrders o ON o.Id=m.OrderId
                JOIN ErpSimulatorDockerDemo.dbo.ErpOrderReceipts e ON e.ExternalReference=o.Id
                WHERE o.Status='Confirmed' AND o.Id IN ({','.join(ids)}) AND m.CompletedAtUtc IS NOT NULL""")
            if len(rows)==len(ids): break
            time.sleep(1)
        assert len(rows)==len(ids)
        results.append(dict(round=r,saveAndDetails=stats(a),queueAndDetails=stats(b),decision=stats([i['ms'] for i in rows])))
        write(stage+'-escrituras',results)
    assert d.sql("SELECT Reserved n FROM ErpSimulatorDockerDemo.dbo.ErpStocks WHERE ItemCode='TP0050'")[0]['n']==31

def expand(stage):
    d.execute_sql("""USE ErpSimulatorDockerDemo;
    BEGIN TRANSACTION;
    ;WITH n AS (SELECT 1 num UNION ALL SELECT num+1 FROM n WHERE num<9470)
    SELECT RIGHT('0000'+CAST(num AS varchar(4)),4) s INTO #b FROM n OPTION(MAXRECURSION 10000);
    INSERT ErpCustomers(Code,Name,Active) SELECT 'VC'+s,'Distribuidora regional de materiales de prueba '+s,1 FROM #b WHERE s<='4490';
    INSERT ErpItems(Code,Name,UnitCode,UnitPrice,Active)
    SELECT 'VP'+s,'Componente industrial de prueba para uso general modelo '+s,'UND',12.3456,1 FROM #b;
    INSERT ErpStocks(ItemCode,WarehouseCode,OnHand,Reserved) SELECT 'VP'+s,'01',1000,0 FROM #b;
    UPDATE ErpCatalogStates SET CurrentVersion+=1, UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;""")
    extended(stage)

def extended(stage):
    def size():
        # La cabecera se genera dentro del contenedor y solo el contador sale por stdout.
        return int(command(*d.COMPOSE,'exec','-T','portal','bash','-ec',r'''
          sed -n 's/.*"ApiKey": "\([^"]*\)".*/X-Api-Key: \1/p' /run/secrets/demo.json |
          curl --cacert /https/ca.crt -H @- -fsS https://erp:8443/sim-api/v1/catalog -o /dev/null -w '%{size_download}'
        '''))
    result=dict(longBytes=size(),long=[])
    assert result['longBytes']>2097152
    for _ in range(2):
        result['long'].append(sync(stage!='antes'))
        write(stage+'-grande',result)
    d.execute_sql("""USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;
    UPDATE ErpCustomers SET Name=Code WHERE Code LIKE 'VC%';
    UPDATE ErpItems SET Name=Code WHERE Code LIKE 'VP%';
    UPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;""")
    result.update(compactBytes=size(),compact=sync())
    assert state()['p']==10000 and state()['c']==5000 and state()['i']==10000
    write(stage+'-grande',result)
    result['repeat']=[sync() for _ in range(3)]
    write(stage+'-grande',result)

if __name__=='__main__':
    stage=sys.argv[1]
    lab.connect(stage)
    for action in sys.argv[2:]:
        if action in ['base','compacto']: k6(stage,action)
        else: {'lineas':lines,'escrituras':writes,'ampliar':expand,'larga':extended}[action](stage)

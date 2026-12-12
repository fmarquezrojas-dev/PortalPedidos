"""Acceso y escenarios MVC con comprobación de efectos en SQL."""
import time, uuid, json, sys, math, statistics, subprocess, re, socket, concurrent.futures
from html import unescape
import laboratorio as lab
from laboratorio import command, capture, d, TOKEN, write, samples, ROOT, K6

def session(user='vendedor'):
    s=d.Session()
    s.login(user+'@portal.test')
    return s

def form(s,path):
    status,url,body=s.request(path)
    assert status==200 and '/Account/' not in url, (status,path)
    return d.Form(body)

def option(s,kind,code):
    return d.smoke.search_option(lambda path:s.request(path)[1:], 'Search'+kind,code)

def data(s, lines, customer='TC0002', edit=None):
    path='/Orders/Edit/'+edit if edit else '/Orders/Create'
    f=form(s,path)
    out={k:f.inputs[k] for k in ['DraftId','CatalogVersion','RequestedDate',TOKEN]}
    if edit: out.update(RowVersion=f.inputs['RowVersion'],AcceptCurrentPrices='true')
    c=option(s,'Customers',customer)
    out.update(CustomerId=c['id'],CustomerProof=c.get('proof',''))
    for i,(code,n) in enumerate(lines):
        p=option(s,'Products',code)
        out.update({f'Lines[{i}].ProductId':p['id'],f'Lines[{i}].Quantity':str(n),f'Lines[{i}].Proof':p.get('proof','')})
    return out

def save(s,fields,edit=False):
    path='/Orders/Edit/'+fields['DraftId'] if edit else '/Orders/Create'
    status,url,body=s.request(path,fields)
    assert status==200 and '/Orders/Details/' in url,(status,url.split('?')[0],re.findall('<li>(.*?)</li>',unescape(body))[:3])
    return str(uuid.UUID(fields['DraftId']))

def submission(s,oid):
    f=form(s,'/Orders/Submit/'+oid)
    return {**{k:f.inputs[k] for k in ['Id','RowVersion',TOKEN]},'ConfirmSubmission':'true'}

def submit(s,oid,fields=None):
    return s.request('/Orders/Submit/'+oid,fields or submission(s,oid))

def access(stage):
    admin=session('admin')
    s=session()
    assert all(s.request(path)[0]==403 for path in ['/Integration','/Audit','/Users'])
    s.logout()
    user='prueba'+uuid.uuid4().hex[:8]
    password=(d.PRIVATE/'seed-password').read_text().strip()
    email=user+'@portal.test'
    code,url,_=admin.request('/Users/Create',{TOKEN:form(admin,'/Users/Create').inputs[TOKEN],'Email':email,
        'Password':password,'ConfirmPassword':password,'Roles':'Vendedor','IsActive':'true','Reason':'Validación de accesos temporales'})
    assert '/Users/Edit/' in url
    uid=str(uuid.UUID(url.rsplit('/',1)[1]))
    active=session(user)
    before=data(active,[('TP0002',5)])
    denied=d.Session()
    for i in range(5):
        f=denied.request('/Account/Login')[2]
        assert '/Account/Login' in denied.request('/Account/Login',{TOKEN:d.Form(f).inputs[TOKEN],
            'Email':email,'Password':'intento-invalido'})[1]
    assert d.sql(f"SELECT Id FROM AspNetUsers WHERE Id='{uid}' AND LockoutEnd>SYSUTCDATETIME()")
    profile=form(admin,'/Users/Edit/'+uid)
    admin.request('/Users/TerminateEmployment/'+uid,{TOKEN:profile.inputs[TOKEN],
        'expectedStamp':profile.inputs['ExpectedConcurrencyStamp'],'reason':'Fin de prueba temporal de acceso'})
    assert d.sql(f"SELECT Id FROM AspNetUsers WHERE Id='{uid}' AND IsActive=0")
    code,url,_=active.request('/Orders/Create',before)
    assert (code in (401,403) or '/Account/Login' in url) and not d.order_state(before['DraftId'])
    write(stage+'-acceso',dict(login=True,logout=True,denied403=3,lockoutAfter=5,terminated=True,openFormDenied=True))

def state():
    return d.sql("""SELECT CurrentVersion v,LastSuccessAtUtc ok,
    (SELECT COUNT(*) FROM Customers) c,(SELECT COUNT(*) FROM Products) p,
    (SELECT COUNT(*) FROM InventorySnapshots) i FROM CatalogSyncStates""")[0]

def marks():
    return d.sql("""SELECT CONVERT(varchar(33),MAX(UpdatedAtUtc),126) c,
      (SELECT CONVERT(varchar(33),MAX(UpdatedAtUtc),126) FROM Products) p,
      (SELECT CONVERT(varchar(33),MAX(ObservedAtUtc),126) FROM InventorySnapshots) i FROM Customers""")[0]

def sync(expect=True, *, full=False):
    prev=marks()
    first=state()
    start=time.monotonic()
    flags = ['-e', 'CatalogSync__AlwaysReconcile=true'] if full else []
    r=subprocess.run(d.COMPOSE+['run','--rm','--no-deps',*flags,'portal','--sync-catalog'],capture_output=True,timeout=180)
    ms=round((time.monotonic()-start)*1000,2)
    logs=(r.stdout+r.stderr).decode('utf8','replace')
    last=state()
    result={'processMs':ms,'before':first,'after':last,'exit':r.returncode,'probes':samples(logs),
        'codes':sorted(set(re.findall(r'\b(?:ERP|CATALOG)_[A-Z_]+\b',logs))),
        'exception':re.findall(r'B2_EXCEPTION (\w+ \w+)',logs)}
    result['updated']=d.sql(f"""SELECT (SELECT COUNT(*) FROM Customers WHERE UpdatedAtUtc>'{prev["c"]}') clients,
        (SELECT COUNT(*) FROM Products WHERE UpdatedAtUtc>'{prev["p"]}') products,
        (SELECT COUNT(*) FROM InventorySnapshots WHERE ObservedAtUtc>'{prev["i"]}') inventory""")[0]
    print(result,flush=True)
    assert (r.returncode==0)==expect
    if not expect: assert first==last and not any(result['updated'].values())
    return result

def change(sql):
    d.execute_sql('USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;\n'+sql+
                  '\nUPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;')
    return sync()

def effects(oid,code):
    return d.sql(f"""SELECT (SELECT COUNT(*) FROM OutboxMessages WHERE OrderId='{oid}') messages,
        (SELECT COUNT(*) FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts WHERE ExternalReference='{oid}') receipts,
        (SELECT Reserved FROM ErpSimulatorDockerDemo.dbo.ErpStocks WHERE ItemCode='{code}') reserved""")[0]

def wait_order(oid):
    for _ in range(90):
        status=d.order_state(oid)[0]['Status']
        if status in ('Confirmed','Rejected'): return status
        time.sleep(.6)
    raise AssertionError('ERP pendiente')

def scenario(stage):
    after=stage=='despues'
    a,b=session(),session()
    existing=save(a,data(a,[('TP0002',2)]))
    edit=data(a,[('TP0002',5)],edit=existing)
    new=data(a,[('TP0002',5)])
    bid=save(b,data(b,[('TP0001',7)],'TC0001'))
    start=time.monotonic()
    assert '/Orders/Details/' in submit(b,bid)[1]
    assert wait_order(bid)=='Confirmed'
    result={'decisionObservedMs':round(1000*(time.monotonic()-start),2),'B':effects(bid,'TP0001'),'reservationSync':sync()}
    assert result['B']==dict(messages=1,receipts=1,reserved=7)
    for fields,is_edit in [(new,False),(edit,True)]:
        oid=fields['DraftId']
        path='/Orders/Edit/'+oid if is_edit else '/Orders/Create'
        status,url,body=a.request(path,fields)
        rows=d.sql(f"SELECT ItemCode,Quantity,UnitPrice FROM SalesOrderLines WHERE OrderId='{oid}'")
        result['edit' if is_edit else 'create']={'first':status,'details':'/Orders/Details/' in url,'firstRows':rows}
        assert status==200
        if after:
            assert '/Orders/Details/' in url and rows[0]['Quantity']==5
            if not is_edit: save(a,fields)
        else:
            f=d.Form(body)
            assert path in url and (rows[0]['Quantity']==2 if is_edit else len(rows)==0)
            assert f.selected['Lines[0].ProductId']==fields['Lines[0].ProductId'] and f.inputs['Lines[0].Quantity']=='5'
            fields['CatalogVersion']=f.inputs['CatalogVersion']
            save(a,fields,is_edit)
        assert len(d.order_state(oid))==1
    shortage=save(a,data(a,[('TP0003',1001)]))
    status,_,body=submit(a,shortage)
    result['shortage']={'status':status,**effects(shortage,'TP0003')}
    assert result['shortage']==dict(status=409,messages=0,receipts=0,reserved=0)
    assert d.order_state(shortage)[0]['Status']=='Draft'
    write(stage+'-mvc',result)
    runs=[sync() for _ in range(3)]
    write(stage+'-repeticiones',runs)
    assert all(r['before']['v']==r['after']['v'] for r in runs)

if __name__=='__main__':
    stage=sys.argv[1]
    lab.connect(stage)
    for action in sys.argv[2:]:
        {'acceso':access,'mvc':scenario}[action](stage)

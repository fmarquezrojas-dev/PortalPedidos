"""Revisión de todos los problemas, pruebas firmadas y concurrencia comercial."""
from casos import *
from capture_browser import chromium, login, expect

def review(stage):
    change("""UPDATE ErpItems SET UnitPrice=32, UnitCode='UND', Active=1 WHERE Code IN ('TP0060','TP0061','TP0062','TP0063');
    UPDATE ErpStocks SET OnHand=1000 WHERE ItemCode IN ('TP0060','TP0061','TP0062','TP0063');
    UPDATE ErpCustomers SET Active=1,Name='Cliente captura 0060' WHERE Code='TC0060';""")
    a=session()
    admin=session('admin')
    result={}
    for case in ('missing','forged','otherUser','future','mixed'):
        f=data(a,[('TP0060',5)])
        k='Lines[0].Proof'
        if case=='missing': f.pop(k)
        if case=='forged': f[k]='X'+f[k][1:-4]
        if case=='otherUser': f[k]=option(admin,'Products','TP0060')['proof']
        if case=='future': f['CatalogVersion']=str(int(f['CatalogVersion'])+1)
        if case=='mixed': f[k]=option(a,'Products','TP0061')['proof']
        status,url,body=a.request('/Orders/Create',f)
        assert status==200 and '/Orders/Create' in url and not d.order_state(f['DraftId']),case
        result[case]='review'
    fs=data(a,[('TP0061',5)])
    customer=data(a,[('TP0060',5)],'TC0060')
    unit=data(a,[('TP0063',2)])
    change("UPDATE ErpStocks SET OnHand=3.9 WHERE ItemCode='TP0061'; UPDATE ErpCustomers SET Name='Cliente revisado' WHERE Code='TC0060'; UPDATE ErpItems SET UnitCode='CAJA' WHERE Code='TP0063';")
    oid=save(a,fs)
    assert submit(a,oid)[0]==409
    result['stockOnly']=dict(saved=True,queue=409,available=option(a,'Products','TP0061')['stock']['available'])
    assert result['stockOnly']['available']==3
    for case,fields,label in [('customer',customer,'Cliente revisado'),('unit',unit,'CAJA')]:
        status,url,body=a.request('/Orders/Create',fields)
        assert status==200 and label in body and not d.order_state(fields['DraftId'])
        result[case]='review'
    pending=data(a,[('TP0060',5)])
    original=data(a,[('TP0060',5),('TP0061',5),('TP0062',4),('TP0063',1)],'TC0060')
    oid=save(a,original)
    direct=submission(a,oid)
    change("""UPDATE ErpItems SET UnitPrice=34 WHERE Code='TP0060';
        UPDATE ErpItems SET Active=0 WHERE Code='TP0063';
        UPDATE ErpStocks SET OnHand=0 WHERE ItemCode='TP0062'""")
    status,url,body=a.request('/Orders/Create',pending)
    assert status==200 and not d.order_state(pending['DraftId'])
    assert '+10.00' in unescape(body)
    f=d.Form(body)
    pending.update({key:f.inputs[key] for key in ('CatalogVersion','CustomerProof','Lines[0].Proof')})
    assert '/Orders/Create' in a.request('/Orders/Create',pending)[1] and not d.order_state(pending['DraftId'])
    pending.update(AcceptCurrentPrices='true')
    save(a,pending)
    assert d.order_state(pending['DraftId'])[0]['Subtotal']==170
    assert submit(a,oid,direct)[0]==409 and effects(oid,'TP0060')['messages']==0
    assert d.order_state(oid)[0]['Subtotal']==480
    errors=[]
    with chromium(d) as browser:
        page=login(browser,d,'vendedor',errors)
        for width,theme in [(1440,'light'),(390,'dark')]:
            page.set_viewport_size(dict(width=width,height=950))
            page.evaluate("v=>localStorage.setItem('portalpedidos.theme',v)",theme)
            page.goto('/Orders/Submit/'+oid)
            for text in ['+10.00','Faltan 2','Faltan 4','Disponibles 0','Producto no disponible']:
                expect(page.locator('tbody')).to_contain_text(text)
            expect(page.get_by_role('button',name='Confirmar envío')).to_be_disabled()
            page.screenshot(path=str(lab.OUT/f'{stage}-revision-{width}.png'),full_page=True)
        assert not errors
    result['review']=dict(shortages=[2,4],price=[32,34],delta=10,inactive=1,blocked=True,acceptedSubtotal=170)
    edit=data(a,[('TP0060',5)],edit=oid)
    change("UPDATE ErpItems SET UnitPrice=35 WHERE Code='TP0060'; UPDATE ErpCustomers SET Active=0 WHERE Code='TC0060'")
    assert '/Orders/Edit' in a.request('/Orders/Edit/'+oid,edit)[1]
    assert submit(a,oid,direct)[0]==409
    assert d.order_state(oid)[0]['Subtotal']==480
    result['changedDuringAcceptance']=True
    result['inactiveCustomer']=True
    new=data(a,[('TP0060',1)])
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        assert list(pool.map(lambda _:save(a,new),range(2)))==[new['DraftId']]*2
    assert len(d.order_state(new['DraftId']))==1
    result['concurrentCreate']=1
    write(stage+'-revision',result)

if __name__=='__main__':
    lab.connect(sys.argv[1])
    review(sys.argv[2])

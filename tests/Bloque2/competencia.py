"""Dos vendedores, último stock, decisión ERP y copia del rechazo."""
from revision import *

def competition(stage):
    admin=session('admin')
    other='venta'+uuid.uuid4().hex[:8]
    password=(d.PRIVATE/'seed-password').read_text().strip()
    _,url,_=admin.request('/Users/Create',{TOKEN:form(admin,'/Users/Create').inputs[TOKEN],
        'Email':other+'@portal.test','Password':password,'ConfirmPassword':password,
        'Roles':'Vendedor','IsActive':'true','Reason':'Competencia de pedidos sintéticos'})
    assert '/Users/Edit/' in url
    sellers=[session(),session(other)]
    change("UPDATE ErpStocks SET OnHand=Reserved+2 WHERE ItemCode='TP0075'; UPDATE ErpItems SET UnitPrice=32 WHERE Code='TP0075'")
    initial=d.sql("SELECT Reserved n FROM ErpSimulatorDockerDemo.dbo.ErpStocks WHERE ItemCode='TP0075'")[0]['n']
    ids=[save(s,data(s,[('TP0075',2)])) for s in sellers]
    submissions=[submission(s,i) for s,i in zip(sellers,ids)]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        jobs=[pool.submit(submit,s,i,p) for s,i,p in zip(sellers,ids,submissions)]
        for job in jobs: assert '/Orders/Details/' in job.result()[1]
    statuses=[wait_order(i) for i in ids]
    assert sorted(statuses)==['Confirmed','Rejected']
    for i in ids:
        result=effects(i,'TP0075')
        assert result==dict(receipts=1,messages=1,reserved=initial+2)
    loser=statuses.index('Rejected')
    source=ids[loser]
    seller=sellers[loser]
    original=d.order_state(source)
    copy='/OrderCopies/Index/'+source
    target='/OrderCopies/Create/'+source
    assert sellers[1-loser].request(copy)[0]==404
    assert session('operador').request(copy)[0]==403
    def preview():
        f=form(seller,copy)
        return {k:f.inputs[k] for k in ('SourceOrderId','DraftId','CatalogVersion','RequestedDate',TOKEN)}
    pending=preview()
    change("UPDATE ErpItems SET UnitPrice=34 WHERE Code='TP0075'")
    assert seller.request(target,{**pending,'ConfirmCopy':'true'})[0]==409
    assert not d.order_state(pending['DraftId'])
    current=preview()
    assert seller.request(target,current)[0]==200 and not d.order_state(current['DraftId'])
    for _ in range(2):
        assert '/Orders/Details/' in seller.request(target,{**current,'ConfirmCopy':'true'})[1]
    assert d.order_state(source)==original
    rows=d.sql(f"SELECT Subtotal,Status FROM SalesOrders WHERE ReplacesOrderId='{source}'")
    assert rows==[dict(Subtotal=68,Status='Draft')]
    assert d.sql(f"SELECT ResultCode FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts WHERE ExternalReference='{source}'")[0]['ResultCode']=='INSUFFICIENT_STOCK'
    assert not d.sql("SELECT ItemCode FROM ErpSimulatorDockerDemo.dbo.ErpStocks WHERE Reserved>OnHand OR Reserved<0")
    write(stage+'-competencia',dict(decisions=sorted(statuses),reason='INSUFFICIENT_STOCK',sent=2,reservedDelta=2,
          negative=0,receipts=2,otherSeller=404,operator=403,changedDuringCopy=409,noConfirmationNoCopy=True,
          oneCopy=True,originPreserved=True,sourceSubtotal=64,newDraftSubtotal=68))
if __name__=='__main__':
    lab.connect(sys.argv[1])
    competition(sys.argv[1])

"""Fallos y recuperación. Solo para la base desechable instrumentada de B2."""
from revision import *

def exercise(stage):
    a=session()
    results={}
    def record(key,value):
        results[key]=value
        write(stage+'-atomicidad',results)
    def stock():
        return option(a,'Products','TP0071')['stock']
    def denied():
        oid=save(a,data(a,[('TP0071',2)]))
        status,_,_=submit(a,oid)
        assert status==409 and d.order_state(oid)[0]['Status']=='Draft' and not effects(oid,'TP0071')['messages']
        return oid
    sync()
    d.execute_sql("""UPDATE InventorySnapshots SET ObservedAtUtc=DATEADD(minute,-7,ObservedAtUtc);
        UPDATE CatalogSyncStates SET InventoryAnchorUtc=DATEADD(minute,-7,InventoryAnchorUtc);""")
    run=sync()
    assert not any(run['updated'].values()) and stock()['status']=='fresh'
    record('oldMaterialization',run)
    d.execute_sql("""DELETE FROM InventorySnapshots WHERE ProductId=(SELECT Id FROM Products WHERE ExternalCode='TP0071')""")
    assert stock()['status']=='missing'
    denied()
    correction=sync()
    assert stock()['available']==1000
    record('missing409Repaired',correction)
    d.execute_sql("""UPDATE InventorySnapshots SET ObservedAtUtc=DATEADD(minute,2,SYSUTCDATETIME())
        WHERE ProductId=(SELECT Id FROM Products WHERE ExternalCode='TP0071')""")
    assert stock()['status']=='stale'
    denied()
    old=sync(False)
    assert 'CATALOG_OLDER_SNAPSHOT' in old['codes']
    record('olderTime',old)
    d.execute_sql("""UPDATE InventorySnapshots SET ObservedAtUtc=DATEADD(minute,-6,SYSUTCDATETIME())
        WHERE ProductId=(SELECT Id FROM Products WHERE ExternalCode='TP0071')""")
    assert stock()['status']=='stale'
    denied()
    sync()
    d.execute_sql("""USE ErpSimulatorDockerDemo; UPDATE ErpCatalogStates SET CurrentVersion-=1 WHERE Id=1;""")
    try:
        previous=sync(False)
        assert 'CATALOG_OLDER_VERSION' in previous['codes']
        record('olderVersion',previous)
    finally:
        d.execute_sql("""USE ErpSimulatorDockerDemo; UPDATE ErpCatalogStates SET CurrentVersion+=1 WHERE Id=1;""")
    d.execute_sql("USE ErpSimulatorDockerDemo; DELETE ErpStocks WHERE ItemCode='TP0071'")
    try:
        bad=sync(False)
        assert 'CATALOG_INVALID' in bad['codes'] and stock()['available']==1000
        record('incomplete',bad)
    finally:
        d.execute_sql("USE ErpSimulatorDockerDemo; INSERT ErpStocks(ItemCode,WarehouseCode,OnHand,Reserved) VALUES('TP0071','01',999,0)")
    different=sync()
    assert stock()['available']==999 and different['updated']['inventory']>0
    record('changedWithoutVersion',different)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        pending=pool.submit(d.execute_sql,"""USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;
          UPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1;
          UPDATE ErpStocks SET OnHand=1000 WHERE ItemCode='TP0071';
          WAITFOR DELAY '00:00:05'; UPDATE ErpItems SET UnitPrice=23 WHERE Code='TP0071'; COMMIT;""")
        time.sleep(.6)
        new=sync()
        pending.result()
    item=option(a,'Products','TP0071')
    assert item['unitPrice']==23 and item['stock']['available']==1000
    record('transactionDuringRead',new)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        held=pool.submit(d.execute_sql,"""BEGIN TRANSACTION;
          EXEC sp_getapplock @Resource=N'PortalPedidos.CatalogSync', @LockMode=N'Exclusive', @LockOwner=N'Transaction';
          WAITFOR DELAY '00:00:09'; COMMIT;""")
        time.sleep(.7)
        busy=sync(False)
        held.result()
    assert 'CATALOG_SYNC_BUSY' in busy['codes']
    record('concurrentLock',busy)
    command(*d.COMPOSE,'stop','erp')
    try:
        # Adelantar seis minutos el intervalo transcurrido sin tocar el reloj del equipo.
        d.execute_sql("""UPDATE CatalogSyncStates SET LastSuccessAtUtc=DATEADD(minute,-6,LastSuccessAtUtc),
            LastObservedAtUtc=DATEADD(minute,-6,LastObservedAtUtc)""")
        down=sync(False)
        assert 'ERP_CONNECTION_FAILED' in down['codes'] and stock()['status']=='stale'
        oid=denied()
        record('outage409',down)
    finally:
        command(*d.COMPOSE,'up','-d','--wait','erp')
    sync()
    assert stock()['status']=='fresh' and '/Orders/Details/' in submit(a,oid)[1]
    assert wait_order(oid)=='Confirmed'
    record('recovered',effects(oid,'TP0071'))

if __name__=='__main__':
    lab.connect(sys.argv[1])
    exercise(sys.argv[1])

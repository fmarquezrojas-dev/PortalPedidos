"""Prueba de actualización sobre la semilla aislada, sin copiar configuraciones ni secretos."""
from casos import *
import tempfile
from lab import copy_sources, inject

def history():
    return {t:d.sql(f"""SELECT COUNT(*) n,CONVERT(varchar(64),HASHBYTES('SHA2_256',
      (SELECT {cols} FROM {t} ORDER BY Id FOR JSON PATH)),2) digest FROM {t}""")[0]
      for t,cols in [('SalesOrders','Id,Status,Subtotal,RequestedDate,OwnerUserId,RowVersion'),
                     ('SalesOrderLines','Id,OrderId,ItemCode,Quantity,UnitPrice,LineAmount'),
                     ('OutboxMessages','Id,OrderId,Status')]}

def deploy(step):
    build=Path(tempfile.mkdtemp(prefix=lab.name+'-build-'))
    copy_sources(build)
    if step=='transporte':
        inject(build/'src/Portal.Infrastructure/Synchronization/CatalogSyncService.cs','return new CatalogSyncResultDto',
          'Console.WriteLine("PP_PERF " + System.Text.Json.JsonSerializer.Serialize(new { op="peak", bytes=System.Diagnostics.Process.GetCurrentProcess().PeakWorkingSet64 }));\n        return new CatalogSyncResultDto')
    command('docker','build','-f','src/Portal.Web/Dockerfile','-t',lab.name+'-portal:local','.',cwd=build,timeout=600)
    old=history()
    command(*d.COMPOSE,'run','--rm','--no-deps','portal','--demo-migrate')
    command(*d.COMPOSE,'up','-d','--no-deps','--wait','portal')
    assert old==history()
    write('migracion-'+step,dict(history=old,unchanged=True,migrations=d.sql("SELECT MigrationId FROM __EFMigrationsHistory ORDER BY MigrationId")))

def transport():
    d.execute_sql("""USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;
      UPDATE ErpCustomers SET Name='Distribuidora regional de materiales de prueba '+RIGHT(Code,4) WHERE Code LIKE 'VC%';
      UPDATE ErpItems SET Name='Componente industrial de prueba para uso general modelo '+RIGHT(Code,4) WHERE Code LIKE 'VP%';
      UPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;""")
    results=[sync()]
    assert state()['p']==10000 and state()['c']==5000 and state()['i']==10000
    d.execute_sql("""USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;
      INSERT ErpItems(Code,Name,UnitCode,UnitPrice,Active) VALUES('EXTRA','Exceso','UND',1,1);
      INSERT ErpStocks(ItemCode,WarehouseCode,OnHand,Reserved) VALUES('EXTRA','01',1,0);
      UPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;""")
    try:
        results.append(sync(False))
        assert 'CATALOG_INVALID' in results[-1]['codes']
    finally:
        d.execute_sql("""USE ErpSimulatorDockerDemo; BEGIN TRANSACTION;
          DELETE ErpStocks WHERE ItemCode='EXTRA'; DELETE ErpItems WHERE Code='EXTRA';
          UPDATE ErpCatalogStates SET CurrentVersion+=1,UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1; COMMIT;""")
    results.append(sync())
    write('transporte',results)

if __name__=='__main__':
    from pathlib import Path
    lab.connect('despues' if sys.argv[1]=='visual' else 'antes')
    assert sys.argv[1] in ('transporte','disponibilidad','revision','final','visual')
    deploy(sys.argv[1])
    if sys.argv[1]=='transporte': transport()

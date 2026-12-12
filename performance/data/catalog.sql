-- El ERP se encuentra vacío tras aplicar sus migraciones.
IF DB_NAME()<>'ErpSimulatorDockerDemo' THROW 51000, 'Unexpected database', 1;
IF NOT EXISTS (SELECT 1 FROM PortalPedidosDockerDemo.sys.extended_properties
               WHERE class=0 AND name='PortalPerformance' AND CONVERT(varchar(16),value)=@labId)
    THROW 51000, 'Missing performance marker', 1;
IF EXISTS (SELECT 1 FROM ErpCatalogStates) OR EXISTS (SELECT 1 FROM ErpItems)
    THROW 51000, 'Catalog already initialized', 1;

BEGIN TRANSACTION;
INSERT ErpCustomers (Code,Name,Active)
SELECT CONCAT('PC',RIGHT(CONCAT('00000',value),5)), CONCAT('Cliente ',value),1
FROM GENERATE_SERIES(1,@customers);
INSERT ErpItems (Code,Name,UnitCode,UnitPrice,Active)
SELECT CONCAT('PP',RIGHT(CONCAT('00000',value),5)), CONCAT('Producto ',value),'UND',
       (1000 + (value * 17 + @seed) % 9000) / 100.0,1
FROM GENERATE_SERIES(1,@products);

-- La misma distribución se usa en las líneas históricas del portal.
WITH history AS (
    SELECT (value + @seed) % @products + 1 AS n, 1 + value % 3 AS qty
    FROM GENERATE_SERIES(1,@orders)
), totals AS (
    SELECT CONCAT('PP',RIGHT(CONCAT('00000',n),5)) AS code, SUM(qty) AS units
    FROM history GROUP BY n
)
INSERT ErpStocks (ItemCode,WarehouseCode,OnHand,Reserved)
SELECT i.Code,'01',100000,COALESCE(t.units,0)
FROM ErpItems i LEFT JOIN totals t ON t.code=i.Code;
INSERT ErpCatalogStates (Id,CurrentVersion,UpdatedAtUtc) VALUES (1,1+@orders,SYSUTCDATETIME());
COMMIT;

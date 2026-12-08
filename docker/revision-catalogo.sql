USE ErpSimulatorDockerDemo;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRAN;
DECLARE @added int = 0;
DECLARE @items TABLE (Code varchar(20), Name nvarchar(100), Price decimal(19,4));
INSERT @items VALUES ('REV-A01',N'Maletín comercial Costa',64.50),
    ('REV-A02',N'Kit de exhibición Oriente',34.80),('REV-R01',N'Muestra Sierra',18.75),
    ('REV-R02',N'Muestra Centro',27.40);
IF EXISTS (SELECT 1 FROM @items i JOIN ErpItems e ON e.Code=i.Code WHERE e.Name<>i.Name OR e.Active=0)
    THROW 51000, 'Codigo de producto ya ocupado.', 1;
IF EXISTS (SELECT 1 FROM ErpCustomers WHERE Code='REV-C10' AND (Name<>N'Comercial Valle Verde' OR Active=0))
    THROW 51000, 'Codigo de cliente ya ocupado.', 1;
INSERT ErpCustomers(Code,Name,Active)
    SELECT 'REV-C10',N'Comercial Valle Verde',1 WHERE NOT EXISTS (SELECT 1 FROM ErpCustomers WHERE Code='REV-C10');
SET @added+=@@ROWCOUNT;
INSERT ErpItems(Code,Name,UnitCode,UnitPrice,Active)
    SELECT Code,Name,'UND',Price,1 FROM @items i WHERE NOT EXISTS (SELECT 1 FROM ErpItems e WHERE e.Code=i.Code);
SET @added+=@@ROWCOUNT;
INSERT ErpStocks(ItemCode,WarehouseCode,OnHand,Reserved)
    SELECT Code,'01',100,0 FROM @items i WHERE NOT EXISTS (SELECT 1 FROM ErpStocks s WHERE s.ItemCode=i.Code AND WarehouseCode='01');
SET @added+=@@ROWCOUNT;
IF @added>0 UPDATE ErpCatalogStates SET CurrentVersion=CurrentVersion+1, UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1;
COMMIT;

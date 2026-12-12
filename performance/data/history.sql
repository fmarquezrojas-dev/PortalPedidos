IF DB_NAME()<>'PortalPedidosDockerDemo' OR NOT EXISTS (SELECT 1 FROM sys.extended_properties
        WHERE class=0 AND name='PortalPerformance' AND CONVERT(varchar(16),value)=@labId)
    THROW 51000, 'Missing performance marker', 1;
IF EXISTS (SELECT 1 FROM SalesOrders) OR EXISTS (SELECT 1 FROM OutboxMessages)
    THROW 51000, 'Expected empty history', 1;
IF (SELECT COUNT(*) FROM Customers) <> @customers OR (SELECT COUNT(*) FROM Products) <> @products
    OR (SELECT COUNT(*) FROM InventorySnapshots) <> @products
    THROW 51000, 'Incomplete synchronization', 1;

BEGIN TRANSACTION;
DECLARE @start datetime2(3)=DATEADD(day,-90,SYSUTCDATETIME());
DECLARE @accounts TABLE (alias varchar(30), roleName varchar(30));
INSERT @accounts VALUES ('vendedor2','Vendedor'),('jefe1','SupervisorComercial'),('jefe2','SupervisorComercial');
INSERT AspNetUsers (Id,UserName,NormalizedUserName,Email,NormalizedEmail,EmailConfirmed,
    PasswordHash,SecurityStamp,ConcurrencyStamp,PhoneNumberConfirmed,TwoFactorEnabled,
    LockoutEnabled,AccessFailedCount,IsActive,CreatedAtUtc)
SELECT NEWID(),e.email,UPPER(e.email),e.email,UPPER(e.email),1,u.PasswordHash,NEWID(),NEWID(),
    0,0,1,0,1,@start
FROM @accounts a CROSS APPLY (SELECT CONCAT(a.alias,'@portal.test') email) e
JOIN AspNetUsers u ON u.Email='vendedor@portal.test';
INSERT AspNetUserRoles SELECT u.Id,r.Id FROM @accounts a
JOIN AspNetUsers u ON u.Email=CONCAT(a.alias,'@portal.test') JOIN AspNetRoles r ON r.Name=a.roleName;
INSERT SalesTeams (Id,Code,Name,SupervisorUserId,IsActive,CreatedAtUtc,UpdatedAtUtc)
SELECT NEWID(),LEFT(Email,5),CONCAT('Equipo ',LEFT(Email,5)),Id,1,@start,@start
FROM AspNetUsers WHERE Email IN ('jefe1@portal.test','jefe2@portal.test');
INSERT SalesTeamMembers (Id,SalesTeamId,UserId,JoinedAtUtc)
SELECT NEWID(),t.Id,u.Id,@start FROM AspNetUsers u JOIN SalesTeams t
ON t.Code=IIF(u.Email='vendedor@portal.test','jefe1','jefe2')
WHERE u.Email IN ('vendedor@portal.test','vendedor2@portal.test');
INSERT CustomerAssignments (Id,CustomerId,SalesTeamMemberId,AssignedByUserId,AssignedAtUtc,AssignmentReason)
SELECT NEWID(),c.Id,m.Id,u.Id,@start,'Asignacion inicial de rendimiento'
FROM Customers c JOIN SalesTeams t ON t.Code=IIF(CONVERT(int,RIGHT(c.ExternalCode,5))%2=1,'jefe1','jefe2')
JOIN SalesTeamMembers m ON m.SalesTeamId=t.Id JOIN AspNetUsers u ON u.Email='admin@portal.test';

SELECT n.value AS n, NEWID() AS oid, NEWID() AS mid, NEWID() AS receipt, NEWID() AS correlation,
    m.UserId,m.SalesTeamId,c.Id AS cid,c.ExternalCode AS customer,c.Name AS customerName,a.Id AS assignment,
    p.Id AS pid,p.ExternalCode AS product,p.Name AS productName,p.UnitPrice,1+n.value%3 AS quantity,
    CONVERT(decimal(19,2),p.UnitPrice*(1+n.value%3)) AS amount,
    DATEADD(minute,-60-(n.value*17)%86400,SYSUTCDATETIME()) AS sent
INTO #h FROM GENERATE_SERIES(1,@orders) n
JOIN Customers c ON c.ExternalCode=CONCAT('PC',RIGHT(CONCAT('00000',(n.value+@seed)%@customers+1),5))
JOIN CustomerAssignments a ON a.CustomerId=c.Id JOIN SalesTeamMembers m ON m.Id=a.SalesTeamMemberId
JOIN Products p ON p.ExternalCode=CONCAT('PP',RIGHT(CONCAT('00000',(n.value+@seed)%@products+1),5));

INSERT SalesOrders (Id,OwnerUserId,SalesTeamId,CustomerId,CustomerAssignmentId,CustomerCode,CustomerName,
    RequestedDate,Currency,Status,Subtotal,CatalogVersion,CreatedAtUtc,UpdatedAtUtc,SubmittedAtUtc,Provider,ExternalOrderId)
SELECT oid,UserId,SalesTeamId,cid,assignment,customer,customerName,DATEADD(day,1,sent),'PEN','Confirmed',amount,
    ROW_NUMBER() OVER (ORDER BY sent,n),DATEADD(second,-15,sent),DATEADD(second,1,sent),sent,'Simulator',
    LOWER(CONCAT('SIM-',REPLACE(receipt,'-',''))) FROM #h ORDER BY n;
INSERT SalesOrderLines (Id,OrderId,LineNumber,ProductId,ItemCode,Description,Quantity,UnitPrice,LineAmount,WarehouseCode)
SELECT NEWID(),oid,1,pid,product,productName,quantity,UnitPrice,amount,'01' FROM #h;
INSERT OrderStatusHistories (OrderId,PreviousStatus,NewStatus,ActorUserId,Reason,OccurredAtUtc,CorrelationId)
SELECT oid,v.previous,v.currentStatus,IIF(v.delay=1,NULL,UserId),'Historial sintetico',DATEADD(second,v.delay,sent),correlation
FROM #h CROSS JOIN (VALUES(NULL,'Draft',-15),('Draft','Queued',0),('Queued','Confirmed',1)) v(previous,currentStatus,delay);

INSERT OutboxMessages (Id,OrderId,IdempotencyKey,Provider,SchemaVersion,PayloadJson,PayloadHash,Status,
    AttemptCount,RecoveryCycle,NextAttemptAtUtc,CreatedAtUtc,CompletedAtUtc)
SELECT mid,oid,oid,'Simulator',1,j.payload,LOWER(CONVERT(char(64),HASHBYTES('SHA2_256',CONVERT(varchar(max),j.payload)),2)),
    'Succeeded',1,0,sent,sent,DATEADD(second,1,sent)
FROM #h CROSS APPLY (SELECT (SELECT 1 schemaVersion,LOWER(CONVERT(char(36),oid)) externalReference,
    customer customerCode,CONVERT(date,DATEADD(day,1,sent)) requestedDate,'PEN' currency,'01' warehouseCode,
    amount subtotal,JSON_QUERY((SELECT 1 lineNumber,product itemCode,quantity,UnitPrice unitPrice,amount lineAmount
    FOR JSON PATH)) lines FOR JSON PATH, WITHOUT_ARRAY_WRAPPER) payload) j;
INSERT IntegrationAttempts (MessageId,AttemptNumber,Operation,StartedAtUtc,FinishedAtUtc,HttpStatus,ResultCode,CorrelationId,DurationMs)
SELECT mid,1,'Submit',sent,DATEADD(second,1,sent),200,'ORDER_ACCEPTED',correlation,1000 FROM #h;
INSERT ErpSimulatorDockerDemo.dbo.ErpOrderReceipts (Id,IdempotencyKey,ExternalReference,PayloadHash,RequestJson,
    Status,ExternalOrderId,ResultCode,ResultMessage,ProcessedAtUtc)
SELECT receipt,oid,oid,m.PayloadHash,m.PayloadJson,'Accepted',o.ExternalOrderId,'ORDER_ACCEPTED',
    'Pedido historico sintetico',DATEADD(second,1,sent) FROM #h h
JOIN SalesOrders o ON o.Id=h.oid JOIN OutboxMessages m ON m.Id=h.mid;
INSERT AuditEvents (ActorUserId,ActorType,Action,EntityType,EntityId,OccurredAtUtc,CorrelationId,SummaryJson)
SELECT UserId,'User','Order.SubmissionQueued','SalesOrder',LOWER(CONVERT(char(36),oid)),sent,correlation,'{}' FROM #h;
IF (SELECT COUNT(*) FROM SalesOrders) <> @orders OR (SELECT COUNT(*) FROM CustomerAssignments) <> @customers
    OR (SELECT COUNT(*) FROM SalesTeamMembers) <> 2 OR EXISTS (SELECT 1 FROM OutboxMessages WHERE Status<>'Succeeded')
    THROW 51000, 'Invalid history', 1;
COMMIT;

-- @before delimita el lote. Se concilia el inventario con todos los pedidos aceptados, incluido el historial.
WITH totals AS (
    SELECT OrderId, SUM(LineAmount) amount,
        SUM(IIF(LineAmount<>ROUND(Quantity*UnitPrice,2),1,0)) invalid
    FROM SalesOrderLines GROUP BY OrderId
), reserved AS (
    SELECT l.ItemCode,SUM(l.Quantity) qty FROM SalesOrderLines l
    JOIN SalesOrders o ON o.Id=l.OrderId WHERE o.Status='Confirmed' GROUP BY l.ItemCode
), ledger AS (
    SELECT o.PublicNumber, o.Status,
      IIF(t.amount IS NULL OR o.Subtotal<>t.amount OR t.invalid<>0 OR o.Currency<>'PEN',1,0) moneyError,
      IIF(o.Status='Draft' AND m.Id IS NULL AND r.Id IS NULL,0,
        IIF(o.Status='Confirmed' AND m.Status='Succeeded' AND m.IdempotencyKey=o.Id AND
            r.Status='Accepted' AND r.ExternalReference=o.Id AND r.IdempotencyKey=o.Id AND
            o.ExternalOrderId=r.ExternalOrderId AND m.PayloadHash=r.PayloadHash AND
            m.PayloadJson=r.RequestJson AND
            CONVERT(decimal(19,2),JSON_VALUE(r.RequestJson,'$.subtotal'))=o.Subtotal,0,1)) mismatch
    FROM SalesOrders o LEFT JOIN totals t ON t.OrderId=o.Id
    LEFT JOIN OutboxMessages m ON m.OrderId=o.Id
    LEFT JOIN ErpSimulatorDockerDemo.dbo.ErpOrderReceipts r ON r.ExternalReference=o.Id
)
SELECT COUNT(*) orders,MAX(PublicNumber) lastNumber,
    SUM(IIF(PublicNumber>@before,1,0)) created,
    SUM(IIF(PublicNumber>@before AND Status='Confirmed',1,0)) confirmed,
    SUM(moneyError) financialErrors,SUM(mismatch) mismatches,
    (SELECT COUNT(*) FROM OutboxMessages) messages,
    (SELECT COUNT(*) FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts) receipts,
    (SELECT COUNT(*) FROM ErpSimulatorDockerDemo.dbo.ErpStocks s FULL JOIN reserved r ON s.ItemCode=r.ItemCode
       WHERE s.ItemCode IS NULL OR COALESCE(r.qty,0)<>s.Reserved OR s.Reserved>s.OnHand) stockErrors,
    (SELECT COUNT(*) FROM ErpSimulatorDockerDemo.dbo.ErpStocks s JOIN reserved r ON s.ItemCode=r.ItemCode
       WHERE s.Reserved>r.qty) excessReservations,
    (SELECT COUNT(*)-COUNT(DISTINCT ExternalReference) FROM ErpSimulatorDockerDemo.dbo.ErpOrderReceipts) duplicateReceipts,
    (SELECT COUNT(*)-COUNT(DISTINCT OrderId) FROM OutboxMessages) duplicateMessages,
    (SELECT COUNT(*) FROM OrderStatusHistories) histories
FROM ledger FOR JSON PATH, WITHOUT_ARRAY_WRAPPER;

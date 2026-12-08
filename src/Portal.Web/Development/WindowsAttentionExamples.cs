using Microsoft.EntityFrameworkCore;
using Portal.Domain.Entities;
using Portal.Domain.Enums;
using Portal.Infrastructure.Integration;
using Portal.Infrastructure.Persistence;
using Portal.Infrastructure.Queries.Integration;

namespace Portal.Web.Development;

internal static class WindowsAttentionExamples
{
    private sealed record Example(string Key, string Owner, IntegrationStatus Status, TimeSpan Age, string? Error = null);
    private static readonly TimeSpan Old = OperationalThresholds.PendingWarningAge + TimeSpan.FromMinutes(4);
    private static readonly Example[] Examples =
    [
        new("WIN-ATN-01", "demo.operaciones", IntegrationStatus.DeadLetter, Old, "ERP_FORBIDDEN"),
        new("WIN-ATN-02", "rev.sierra.a", IntegrationStatus.Unknown, Old, "ERP_TIMEOUT"),
        new("WIN-ATN-03", "demo.operaciones", IntegrationStatus.Processing, Old),
        new("WIN-ATN-04", "demo.documental", IntegrationStatus.Pending, Old),
        new("WIN-ATN-05", "demo.logistica", IntegrationStatus.Pending, TimeSpan.Zero)
    ];

    public static async Task RefreshAsync(PortalDbContext db)
    {
        var customer = await db.Customers.SingleAsync(c => c.ExternalCode == "C001" && c.IsActive);
        var product = await db.Products.SingleAsync(p => p.ExternalCode == "P001" && p.IsActive);
        var version = await db.CatalogSyncStates.Where(s => s.Id == 1).Select(s => s.CurrentVersion).SingleAsync();
        var now = DateTime.UtcNow;
        foreach (var example in Examples)
        {
            var owner = await db.Users.SingleAsync(u => u.NormalizedEmail == (example.Owner + "@portal.test").ToUpper() && u.IsActive);
            var message = await db.OutboxMessages.SingleOrDefaultAsync(m => m.DevelopmentScenario == example.Key);
            var created = now - example.Age;
            SalesOrder order;
            if (message == null)
            {
                var team = await db.SalesTeamMembers.Where(m => m.UserId == owner.Id && m.LeftAtUtc == null)
                    .Select(m => (Guid?)m.SalesTeamId).SingleOrDefaultAsync();
                order = new SalesOrder { OwnerUserId = owner.Id, SalesTeamId = team, CustomerId = customer.Id,
                    CustomerCode = customer.ExternalCode, CustomerName = customer.Name,
                    RequestedDate = DateOnly.FromDateTime(now.AddDays(3)), Status = OrderStatus.Queued,
                    Subtotal = decimal.Round(product.UnitPrice, 2, MidpointRounding.AwayFromZero), CatalogVersion = version };
                var line = new SalesOrderLine { OrderId = order.Id, ProductId = product.Id, ItemCode = product.ExternalCode,
                    Description = product.Name, LineNumber = 1, Quantity = 1, UnitPrice = product.UnitPrice, LineAmount = order.Subtotal };
                var payload = OrderPayload.Encode(order, [line]);
                message = new OutboxMessage { DevelopmentScenario = example.Key, OrderId = order.Id,
                    IdempotencyKey = order.Id, PayloadJson = payload.Json, PayloadHash = payload.Hash };
                db.SalesOrders.Add(order);
                db.SalesOrderLines.Add(line);
                db.OutboxMessages.Add(message);
            }
            else
            {
                order = await db.SalesOrders.SingleAsync(o => o.Id == message.OrderId);
                if (order.OwnerUserId != owner.Id || order.Provider != "Simulator" || message.Provider != "Simulator" ||
                    order.Status != OrderStatus.Queued || message.IdempotencyKey != order.Id)
                    throw new InvalidOperationException($"El pedido del escenario {example.Key} cambió. Se conserva.");
                // Los ejemplos abiertos conservan su historia. Solo la muestra dentro de plazo
                // necesita renovar su instante inicial cuando se solicita la regeneración.
                if (example.Age != TimeSpan.Zero && message.Status == example.Status)
                {
                    Console.WriteLine($"{example.Key} · pedido #{order.PublicNumber} · {message.Status}");
                    continue;
                }
                if (example.Age != TimeSpan.Zero)
                    created = order.CreatedAtUtc;
                else if (order.RequestedDate < DateOnly.FromDateTime(now))
                {
                    order.RequestedDate = DateOnly.FromDateTime(now.AddDays(3));
                    var lines = await db.SalesOrderLines.Where(l => l.OrderId == order.Id)
                        .OrderBy(l => l.LineNumber).ToListAsync();
                    (message.PayloadJson, message.PayloadHash) = OrderPayload.Encode(order, lines);
                }
            }

            order.CreatedAtUtc = created;
            order.SubmittedAtUtc = created;
            order.UpdatedAtUtc = created;
            message.Status = example.Status;
            message.CreatedAtUtc = created;
            message.NextAttemptAtUtc = example.Status == IntegrationStatus.Unknown ? now.AddMinutes(1) : created;
            message.LastErrorCode = example.Error;
            bool attempted = example.Status != IntegrationStatus.Pending;
            message.AttemptCount = attempted ? 1 : 0;
            message.CompletedAtUtc = example.Status == IntegrationStatus.DeadLetter ? created.AddSeconds(2) : null;
            bool interrupted = example.Status == IntegrationStatus.Processing;
            message.LeaseOwner = interrupted ? Guid.NewGuid() : null;
            message.LeaseUntilUtc = interrupted ? created.AddMinutes(2) : null;

            if (attempted)
            {
                var previous = await db.IntegrationAttempts.Where(a => a.MessageId == message.Id)
                    .OrderByDescending(a => a.AttemptNumber).FirstOrDefaultAsync();
                var start = previous?.FinishedAtUtc ?? created;
                var finish = start.AddSeconds(2) < now ? start.AddSeconds(2) : now;
                var attempt = new IntegrationAttempt { MessageId = message.Id, AttemptNumber = (previous?.AttemptNumber ?? 0) + 1,
                    Operation = "Submit", CorrelationId = Guid.NewGuid(), StartedAtUtc = start };
                db.IntegrationAttempts.Add(attempt);
                attempt.FinishedAtUtc = interrupted ? null : finish;
                attempt.DurationMs = interrupted ? null : (long)(finish - start).TotalMilliseconds;
                if (example.Status == IntegrationStatus.DeadLetter) message.CompletedAtUtc = finish;
                order.UpdatedAtUtc = interrupted ? start : finish;
                attempt.ResultCode = example.Error ?? "STARTED";
                attempt.HttpStatus = example.Status == IntegrationStatus.DeadLetter ? 403 : null;
                attempt.ErrorSummary = example.Error == null ? null : "Incidencia simulada para inspección local.";
            }
            await db.SaveChangesAsync();
            Console.WriteLine($"{example.Key} · pedido #{order.PublicNumber} · {message.Status}");
        }
    }
}

using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Identity;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Portal.Application.DTOs.Orders;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;
using Portal.Infrastructure.Persistence;
using Portal.Infrastructure.Queries.Customers;
using Portal.Infrastructure.Services.Customers;
using Portal.Infrastructure.Services.Orders;
using Portal.Web.Security;

// Ejecutable manual de la demo. El portal no referencia este proyecto.
var cases = new Dictionary<Guid, (string Seller, string Sku, bool Hold)>
{
    [Guid.Parse("9eb2e843-e04c-52df-b942-0a40fd5007ab")] = ("rev.sierra.a", "P003", true),
    [Guid.Parse("cbdcd375-e650-5c2c-bd6e-71a2f84af1ec")] = ("rev.sierra.b", "REV-R01", false),
    [Guid.Parse("1d3735e6-336d-5baf-8efe-789362a22b62")] = ("rev.oriente.b", "P008", true),
    [Guid.Parse("714b2a20-438a-508c-bbc6-52aba953dab6")] = ("rev.centro.a", "REV-R02", false)
};
if (args.Length != 1 || !Guid.TryParse(args[0], out var id) || !cases.TryGetValue(id, out var scenario)
    || Environment.GetEnvironmentVariable("PORTAL_DOCKER_DEMO") != "true"
    || Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") != "Development"
    || Environment.GetEnvironmentVariable("DOTNET_RUNNING_IN_CONTAINER") != "true")
    throw new InvalidOperationException("Se requiere un pedido del lote y la demo Docker de desarrollo.");

var config = new ConfigurationBuilder().AddJsonFile("/run/secrets/demo.json").Build();
var connection = config.GetConnectionString("PortalDb");
var destination = new SqlConnectionStringBuilder(connection);
if (destination.DataSource != "sql,1433" || destination.InitialCatalog != "PortalPedidosDockerDemo")
    throw new InvalidOperationException("Base inesperada.");
var services = new ServiceCollection();
services.AddLogging();
services.AddDbContext<PortalDbContext>(o => o.UseSqlServer(connection));
services.AddIdentityCore<ApplicationUser>().AddRoles<IdentityRole>().AddEntityFrameworkStores<PortalDbContext>();
using var provider = services.BuildServiceProvider();
using var scope = provider.CreateScope();
var db = scope.ServiceProvider.GetRequiredService<PortalDbContext>();
var users = scope.ServiceProvider.GetRequiredService<UserManager<ApplicationUser>>();
var user = await users.FindByEmailAsync(scenario.Seller + "@portal.test");
if (user == null || !user.IsActive || await users.IsLockedOutAsync(user)
    || !await users.IsInRoleAsync(user, AppRoles.Seller)
    || !await users.CheckPasswordAsync(user, File.ReadAllText("/run/secrets/seed-password").Trim()))
    throw new InvalidOperationException("No se pudo validar al vendedor de prueba.");
var principal = await scope.ServiceProvider.GetRequiredService<IUserClaimsPrincipalFactory<ApplicationUser>>().CreateAsync(user);
var actor = new CurrentUser(new HttpContextAccessor { HttpContext = new DefaultHttpContext { User = principal } });
var portfolio = new CommercialPortfolioQuery(db, actor, TimeProvider.System);
var eligibility = new CustomerEligibilityService(portfolio, actor, config, TimeProvider.System);
var drafts = new OrderDraftService(db, actor, eligibility, portfolio,
    new Portal.Web.Security.SelectionProof(new Microsoft.AspNetCore.DataProtection.EphemeralDataProtectionProvider(), actor));
var line = await db.SalesOrderLines.AsNoTracking().SingleAsync(l => l.OrderId == id);
var order = await db.SalesOrders.AsNoTracking().SingleAsync(o => o.Id == id && o.OwnerUserId == user.Id);
if (line.ItemCode != scenario.Sku) throw new InvalidOperationException("Producto ajeno al escenario.");

// QueueAsync abre y confirma la transacción comercial. Antes de su único guardado,
// programar el mensaje o cambiar el precio del SKU de prueba en esa misma transacción.
// Una caída revierte juntas la preparación y la confirmación del envío.
db.SavingChanges += (_, _) =>
{
    var message = db.ChangeTracker.Entries<OutboxMessage>().Single(e => e.State == EntityState.Added).Entity;
    if (message.OrderId != id || db.Database.CurrentTransaction == null)
        throw new InvalidOperationException("Mensaje o transacción inesperados.");
    if (scenario.Hold)
    {
        message.NextAttemptAtUtc = new DateTime(2099, 1, 1, 0, 0, 0, DateTimeKind.Utc);
    }
    else
    {
        // El ERP decidirá por sí mismo cuando reciba el precio antiguo.
        int changed = db.Database.ExecuteSqlInterpolated(
            $"UPDATE ErpSimulatorDockerDemo.dbo.ErpItems SET UnitPrice=UnitPrice+1 WHERE Code={line.ItemCode} AND UnitPrice={line.UnitPrice}");
        if (changed != 1) throw new InvalidOperationException("El precio del SKU de revisión ha cambiado.");
        db.Database.ExecuteSqlRaw("UPDATE ErpSimulatorDockerDemo.dbo.ErpCatalogStates SET CurrentVersion=CurrentVersion+1, UpdatedAtUtc=SYSUTCDATETIME() WHERE Id=1");
    }
    db.AuditEvents.Add(new AuditEvent
    {
        ActorType = "User", ActorUserId = user.Id, EntityId = id.ToString(), EntityType = "SalesOrder",
        Action = scenario.Hold ? "Demo.DispatchScheduled" : "Demo.ErpPriceChanged",
        OccurredAtUtc = DateTime.UtcNow, CorrelationId = id,
        SummaryJson = System.Text.Json.JsonSerializer.Serialize(new { lot = "REV-COM-1", sku = line.ItemCode,
            nextAttemptUtc = message.NextAttemptAtUtc })
    });
};
if (!await drafts.QueueAsync(new SubmitOrderDraftRequest { Id = id, RowVersion = order.RowVersion }))
    throw new InvalidOperationException("El vendedor no pudo enviar el pedido.");

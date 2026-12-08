using System.Data;
using System.Text.Json;
using Microsoft.AspNetCore.Identity;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Portal.Application.Interfaces.Erp;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;
using Portal.Infrastructure.Persistence;

namespace Portal.Web.Development;

internal sealed class WindowsDemo(PortalDbContext db, UserManager<ApplicationUser> users, IConfiguration config)
{
    private sealed record TeamDefinition(string Region, string Name, string Supervisor, string[] Members);

    public static async Task RunAsync(WebApplication app, bool onlyAttention)
    {
        var sql = new SqlConnectionStringBuilder(app.Configuration.GetConnectionString("PortalDb"));
        var localServers = new[] { "localhost", ".", "(local)", Environment.MachineName };
        bool localDb = sql.DataSource.StartsWith(@"(localdb)\", StringComparison.OrdinalIgnoreCase)
            && sql.IntegratedSecurity;
        if (!app.Environment.IsDevelopment() || !OperatingSystem.IsWindows() ||
            !(localDb || localServers.Contains(sql.DataSource, StringComparer.OrdinalIgnoreCase)) ||
            !string.Equals(sql.InitialCatalog, "PortalDb", StringComparison.OrdinalIgnoreCase) ||
            !Uri.TryCreate(app.Configuration["Erp:BaseUrl"], UriKind.Absolute, out var erp) ||
            erp != new Uri("https://localhost:7117/"))
            throw new InvalidOperationException("Esta carga requiere Windows, Development, PortalDb local y el simulador de 7117.");

        using var scope = app.Services.CreateScope();
        var services = scope.ServiceProvider;
        // Validar el contrato autenticado del simulador antes de escribir.
        await services.GetRequiredService<IErpClient>().GetCatalogAsync();
        var db = services.GetRequiredService<PortalDbContext>();
        if (!onlyAttention) await db.Database.MigrateAsync();

        await using var tx = await db.Database.BeginTransactionAsync(IsolationLevel.Serializable);
        await db.Database.ExecuteSqlRawAsync("""
            DECLARE @rc int;
            EXEC @rc=sys.sp_getapplock @Resource=N'PortalPedidos.WindowsDemo', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=15000;
            IF @rc < 0 THROW 51100, 'Otra carga local está en curso.', 1;
            """);
        if (!onlyAttention)
        {
            await db.Database.ExecuteSqlRawAsync("""
                DECLARE @rc int;
                EXEC @rc=sys.sp_getapplock @Resource=N'PortalPedidos.UserAdministration', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=15000;
                IF @rc < 0 THROW 51101, 'Gestión de usuarios en curso.', 1;
                EXEC @rc=sys.sp_getapplock @Resource=N'PortalPedidos.SalesTeams', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=15000;
                IF @rc < 0 THROW 51102, 'Gestión de equipos en curso.', 1;
                """);
            await DevelopmentRoleSeeder.RunAsync(services.GetRequiredService<RoleManager<IdentityRole>>());
            var seed = new WindowsDemo(db, services.GetRequiredService<UserManager<ApplicationUser>>(), app.Configuration);
            await seed.SeedOrganizationAsync(app.Environment.ContentRootPath);
        }
        await db.Database.ExecuteSqlRawAsync("""
            DECLARE @rc int;
            EXEC @rc=sys.sp_getapplock @Resource=N'PortalPedidos.Outbox', @LockMode='Exclusive', @LockOwner='Transaction', @LockTimeout=5000;
            IF @rc < 0 THROW 51103, 'La cola está ocupada. Vuelve a ejecutar la carga.', 1;
            """);
        await WindowsAttentionExamples.RefreshAsync(db);
        await tx.CommitAsync();
        Console.WriteLine("Carga confirmada en PortalDb.");
    }

    private async Task SeedOrganizationAsync(string root)
    {
        var definitions = JsonSerializer.Deserialize<TeamDefinition[]>(
            await File.ReadAllTextAsync(Path.Combine(root, "Development", "commercial-teams.json")),
            JsonSerializerOptions.Web) ?? throw new InvalidDataException("Faltan las definiciones de equipos.");

        foreach (var t in definitions)
        {
            var supervisor = await AccountAsync("rev.sup." + t.Supervisor, AppRoles.SalesSupervisor, "Jefe comercial");
            string code = "REV-" + t.Region.ToUpperInvariant();
            var team = await db.SalesTeams.SingleOrDefaultAsync(x => x.Code == code);
            if (team == null)
            {
                team = new SalesTeam { Code = code, Name = t.Name, SupervisorUserId = supervisor.Id,
                    CreatedAtUtc = DateTime.UtcNow, UpdatedAtUtc = DateTime.UtcNow };
                db.SalesTeams.Add(team);
                await db.SaveChangesAsync();
            }
            else if (!team.IsActive || team.SupervisorUserId != supervisor.Id || team.Name != t.Name)
                throw new InvalidOperationException($"El equipo {code} tiene otra configuración. Se conserva.");

            foreach (string alias in t.Members)
            {
                var seller = await AccountAsync(alias, AppRoles.Seller, "Ejecutivo de cuentas corporativas");
                var active = await db.SalesTeamMembers.SingleOrDefaultAsync(m => m.UserId == seller.Id && m.LeftAtUtc == null);
                if (active?.SalesTeamId == team.Id) continue;
                if (active != null || await db.SalesTeamMembers.AnyAsync(m => m.UserId == seller.Id && m.SalesTeamId == team.Id))
                    throw new InvalidOperationException($"Se conserva la asignación o baja existente de {seller.Email}.");
                db.SalesTeamMembers.Add(new SalesTeamMember { SalesTeamId = team.Id, UserId = seller.Id, JoinedAtUtc = DateTime.UtcNow });
                await db.SaveChangesAsync();
            }
        }

        await AccountAsync("demo.direccion", AppRoles.CommercialManagement, "Gerente general");
        await AccountAsync("demo.logistica", AppRoles.AssignedOrderReader, "Coordinador de logística y despacho");
        await AccountAsync("demo.operaciones", AppRoles.OperationsReader, "Jefe de operaciones");
        await AccountAsync("demo.documental", AppRoles.AssignedOrderReader, "Analista administrativo");
        await AccountAsync("demo.erp", AppRoles.IntegrationReader, "Analista de integraciones ERP");
        await AccountAsync("demo.recuperacion", AppRoles.RecoveryOperator, "Analista de integraciones ERP");
        await AccountAsync("demo.auditoria", AppRoles.Auditor, "Auditor interno");
        await AccountAsync("demo.ti", AppRoles.Admin, "Administrador del portal");
    }

    private async Task<ApplicationUser> AccountAsync(string alias, string role, string title)
    {
        string email = alias + "@portal.test";
        var user = await users.FindByEmailAsync(email);
        if (user != null)
        {
            if (!user.IsActive || !await users.IsInRoleAsync(user, role))
                throw new InvalidOperationException($"Se conservan el estado y los roles actuales de {email}.");
            return user;
        }
        var password = config[role switch {
            AppRoles.Admin => "WindowsDemo:AdminPassword",
            AppRoles.RecoveryOperator => "WindowsDemo:RecoveryPassword",
            _ => "WindowsDemo:Password"
        }]
            ?? throw new InvalidOperationException("Ejecuta scripts/Cargar-DemoLocal.ps1 para preparar las credenciales de demostración.");
        var position = await db.ProfessionalPositions.SingleAsync(p => p.Title == title);
        user = new ApplicationUser { UserName = email, Email = email, ProfessionalPositionId = position.Id };
        Ensure(await users.CreateAsync(user, password));
        Ensure(await users.AddToRoleAsync(user, role));
        db.PositionAssignments.Add(new PositionAssignment { UserId = user.Id, PositionId = position.Id,
            AssignedAtUtc = user.CreatedAtUtc });
        db.AuditEvents.Add(new AuditEvent { ActorType = "System", Action = "Demo.AccountCreated", EntityType = "User",
            EntityId = user.Id, OccurredAtUtc = user.CreatedAtUtc, CorrelationId = Guid.NewGuid(),
            SummaryJson = JsonSerializer.Serialize(new { source = "WindowsDemo", email, role, title }) });
        await db.SaveChangesAsync();
        return user;
    }

    private static void Ensure(IdentityResult result)
    {
        if (!result.Succeeded) throw new InvalidOperationException(string.Join(", ", result.Errors.Select(e => e.Code)));
    }
}

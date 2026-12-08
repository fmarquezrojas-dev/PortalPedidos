using System;
using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Portal.Application.DTOs.Security;
using Portal.Application.Exceptions;
using Portal.Application.Interfaces.Security;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;
using Portal.Infrastructure.Persistence;
namespace Portal.Infrastructure.Services.Security;

public sealed class UserAdministrationService : IUserAdministrationService
{
    private readonly PortalDbContext _db;
    private readonly UserManager<ApplicationUser> _users;
    private readonly ICurrentUser _currentUser;
    private static readonly IReadOnlyList<string> Assignable = AppRoles.All;

    public UserAdministrationService(PortalDbContext db, UserManager<ApplicationUser> users, ICurrentUser currentUser)
    { _db = db; _users = users; _currentUser = currentUser; }

    private async Task<string> RequireAdminAsync(CancellationToken ct)
    {
        string? id = _currentUser.UserId;
        if (!_currentUser.IsAuthenticated || string.IsNullOrWhiteSpace(id))
            throw new UnauthorizedAccessException();
        bool allowed = await (from u in _db.Users.AsNoTracking()
            join ur in _db.UserRoles.AsNoTracking() on u.Id equals ur.UserId
            join r in _db.Roles.AsNoTracking() on ur.RoleId equals r.Id
            where u.Id == id && u.IsActive && r.Name == AppRoles.Admin select u.Id).AnyAsync(ct);
        if (!allowed) throw new UnauthorizedAccessException();
        return id;
    }

    public async Task<ManagedUserPageDto> SearchAsync(string? search, bool? isActive, int pageNumber, CancellationToken cancellationToken = default)
    {
        await RequireAdminAsync(cancellationToken);
        search = string.IsNullOrWhiteSpace(search) ? null : search.Trim();
        if (search?.Length > 100) throw new UserAdministrationException("La búsqueda no puede superar 100 caracteres.");
        var query = _db.Users.AsNoTracking();
        if (search is not null) query = query.Where(u => u.Email != null && u.Email.Contains(search));
        var counts = await query.GroupBy(user => user.IsActive)
            .Select(group => new { Active = group.Key, Count = group.Count() })
            .ToDictionaryAsync(row => row.Active, row => row.Count, cancellationToken);
        int matchingCount = counts.Values.Sum();
        int count = isActive.HasValue ? counts.GetValueOrDefault(isActive.Value) : matchingCount;
        int adminCount = await (from user in query
            join membership in _db.UserRoles on user.Id equals membership.UserId
            join role in _db.Roles on membership.RoleId equals role.Id
            where role.Name == AppRoles.Admin select user.Id).CountAsync(cancellationToken);
        if (isActive.HasValue) query = query.Where(user => user.IsActive == isActive.Value);
        int page = Math.Clamp(pageNumber, 1, Math.Max(1, (int)Math.Ceiling(count / 20d)));
        var items = await query.OrderBy(u => u.Email).ThenBy(u => u.Id).Skip((page - 1) * 20).Take(20)
            .Select(u => new ManagedUserItemDto { Id = u.Id, Email = u.Email ?? "", IsActive = u.IsActive, CreatedAtUtc = u.CreatedAtUtc,
                PositionArea = u.ProfessionalPosition == null ? null : u.ProfessionalPosition.Area,
                PositionTitle = u.ProfessionalPosition == null ? null : u.ProfessionalPosition.Title })
            .ToListAsync(cancellationToken);
        var ids = items.Select(u => u.Id).ToArray();
        var assignments = await (from ur in _db.UserRoles.AsNoTracking()
            join r in _db.Roles.AsNoTracking() on ur.RoleId equals r.Id
            where ids.Contains(ur.UserId) select new { ur.UserId, r.Name }).ToListAsync(cancellationToken);
        foreach (var item in items) item.Roles = assignments.Where(r => r.UserId == item.Id && r.Name != null)
            .Select(r => r.Name!).OrderBy(r => r).ToArray();
        return new ManagedUserPageDto { Search = search, IsActive = isActive, PageNumber = page,
            TotalCount = count, MatchingCount = matchingCount, ActiveCount = counts.GetValueOrDefault(true), AdminCount = adminCount, Items = items };
    }

    public async Task<IReadOnlyList<string>> GetAssignableRolesAsync(CancellationToken cancellationToken = default)
    {
        await RequireAdminAsync(cancellationToken);
        return await _db.Roles.AsNoTracking().Where(r => r.Name != null && Assignable.Contains(r.Name))
            .OrderBy(r => r.Name).Select(r => r.Name!).ToListAsync(cancellationToken);
    }

    public async Task<ManagedUserEditDto?> GetAsync(string id, CancellationToken cancellationToken = default)
    {
        await RequireAdminAsync(cancellationToken);
        var user = await _db.Users.AsNoTracking().SingleOrDefaultAsync(u => u.Id == id, cancellationToken);
        if (user is null) return null;
        var roles = await (from ur in _db.UserRoles.AsNoTracking()
            join r in _db.Roles.AsNoTracking() on ur.RoleId equals r.Id
            where ur.UserId == id && r.Name != null select r.Name!).ToListAsync(cancellationToken);
        var positions = await _db.ProfessionalPositions.AsNoTracking().OrderBy(p => p.Area).ThenBy(p => p.Title)
            .Select(p => new PositionOption(p.Id, p.Area, p.Title, p.Function)).ToListAsync(cancellationToken);
        var teams = await _db.SalesTeams.AsNoTracking()
            .Where(t => t.IsActive && (t.SupervisorUserId == id || _db.SalesTeamMembers.Any(m =>
                m.SalesTeamId == t.Id && m.UserId == id && m.LeftAtUtc == null)))
            .OrderBy(t => t.Code).Select(t => new UserTeam(t.Id, t.Code, t.Name, t.SupervisorUserId == id))
            .ToListAsync(cancellationToken);
        var assignments = await (from a in _db.PositionAssignments.AsNoTracking()
            join author in _db.Users on a.EndedByUserId equals author.Id into authors
            from author in authors.DefaultIfEmpty()
            where a.UserId == id
            orderby a.EndedAtUtc descending, a.AssignedAtUtc descending, a.Id
            select new UserPositionAssignment(a.Id, a.PositionId, a.AssignedAtUtc, a.EndedAtUtc,
                author.Email, a.EndReason)).ToListAsync(cancellationToken);
        var termination = await (from t in _db.EmploymentTerminations.AsNoTracking()
            join author in _db.Users on t.RecordedByUserId equals author.Id
            where t.UserId == id
            select new TerminationDetails(t.EffectiveAtUtc, author.Email ?? author.Id, t.Reason))
            .SingleOrDefaultAsync(cancellationToken);
        return new ManagedUserEditDto { Id = id, Email = user.Email ?? "", IsActive = user.IsActive,
            ConcurrencyStamp = user.ConcurrencyStamp ?? "", Roles = roles, PositionId = user.ProfessionalPositionId,
            Positions = positions, Teams = teams, Assignments = assignments, Termination = termination };
    }

    public async Task<bool> SetPositionAsync(string id, string expectedStamp, int positionId, CancellationToken cancellationToken = default)
    {
        await using var transaction = await _db.Database.BeginTransactionAsync(cancellationToken);
        await LockAsync(cancellationToken);
        string actor = await RequireAdminAsync(cancellationToken);
        var user = await _db.Users.SingleOrDefaultAsync(u => u.Id == id, cancellationToken);
        if (user is null) return false;
        await RequireOngoingEmploymentAsync(id, cancellationToken);
        if (await _db.PositionAssignments.AnyAsync(a => a.UserId == id && a.PositionId == positionId && a.EndedAtUtc == null, cancellationToken))
            return true;
        CheckStamp(user, expectedStamp);
        if (!await _db.ProfessionalPositions.AnyAsync(p => p.Id == positionId, cancellationToken))
            throw new UserAdministrationException("Selecciona un cargo del catálogo.");
        var assignment = new PositionAssignment { UserId = id, PositionId = positionId,
            AssignedAtUtc = DateTime.UtcNow, AssignedByUserId = actor };
        _db.PositionAssignments.Add(assignment);
        user.ProfessionalPositionId = positionId;
        user.ConcurrencyStamp = Guid.NewGuid().ToString();
        AddAudit(actor, id, "User.PositionUpdated", new { assignmentId = assignment.Id, positionId });
        await _db.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return true;
    }

    public async Task<bool> EndPositionAsync(string id, string expectedStamp, Guid assignmentId, string reason, CancellationToken ct = default)
    {
        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        await LockAsync(ct);
        string actor = await RequireAdminAsync(ct);
        var assignment = await _db.PositionAssignments.SingleOrDefaultAsync(a => a.Id == assignmentId && a.UserId == id, ct);
        if (assignment is null) return false;
        if (assignment.EndedAtUtc.HasValue) return true;
        var user = await _db.Users.SingleAsync(u => u.Id == id, ct);
        CheckStamp(user, expectedStamp);
        assignment.EndReason = ValidateReason(reason);
        assignment.EndedAtUtc = DateTime.UtcNow;
        assignment.EndedByUserId = actor;
        if (user.ProfessionalPositionId == assignment.PositionId)
            user.ProfessionalPositionId = await _db.PositionAssignments
                .Where(a => a.UserId == id && a.Id != assignmentId && a.EndedAtUtc == null)
                .OrderByDescending(a => a.AssignedAtUtc).ThenBy(a => a.Id)
                .Select(a => (int?)a.PositionId).FirstOrDefaultAsync(ct);
        user.ConcurrencyStamp = Guid.NewGuid().ToString();
        AddAudit(actor, id, "User.PositionEnded", new { assignmentId, assignment.PositionId, assignment.EndedAtUtc });
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
        return true;
    }

    public async Task<bool> TerminateEmploymentAsync(string id, string expectedStamp, string reason, CancellationToken ct = default)
    {
        await using var tx = await _db.Database.BeginTransactionAsync(ct);
        await LockAsync(ct);
        string actor = await RequireAdminAsync(ct);
        if (id == actor) throw new UserAdministrationException("No puedes registrar tu propio cese.");
        var user = await _db.Users.SingleOrDefaultAsync(u => u.Id == id, ct);
        if (user is null) return false;
        if (await _db.EmploymentTerminations.AnyAsync(t => t.UserId == id, ct)) return true;
        CheckStamp(user, expectedStamp);
        reason = ValidateReason(reason);
        // Cartera y suplencias también bloquean SalesTeams al modificar sus relaciones.
        await _db.Database.ExecuteSqlRawAsync("""
            DECLARE @result int;
            EXEC @result = sys.sp_getapplock @Resource=N'PortalPedidos.SalesTeams',
                @LockMode=N'Exclusive', @LockOwner=N'Transaction', @LockTimeout=5000;
            IF @result < 0 THROW 51070, 'No se pudo bloquear la gestión de equipos.', 1;
            """, ct);
        DateTime now = DateTime.UtcNow;
        _db.EmploymentTerminations.Add(new EmploymentTermination { UserId = id,
            EffectiveAtUtc = now, RecordedByUserId = actor, Reason = reason });
        const string closure = "Cierre por baja de la cuenta.";
        await _db.PositionAssignments.Where(a => a.UserId == id && a.EndedAtUtc == null)
            .ExecuteUpdateAsync(s => s.SetProperty(a => a.EndedAtUtc, now)
                .SetProperty(a => a.EndedByUserId, actor).SetProperty(a => a.EndReason, closure), ct);
        var memberships = _db.SalesTeamMembers.Where(m => m.UserId == id);
        var memberIds = memberships.Select(m => m.Id);
        var portfolio = _db.CustomerAssignments.Where(a => memberIds.Contains(a.SalesTeamMemberId));
        var assignmentIds = portfolio.Select(a => a.Id);
        await _db.CustomerCoverages.Where(c => c.RevokedAtUtc == null && c.EndsAtUtc > now &&
                (assignmentIds.Contains(c.AssignmentId) || memberIds.Contains(c.SubstituteMemberId)))
            .ExecuteUpdateAsync(s => s.SetProperty(c => c.RevokedAtUtc, now)
                .SetProperty(c => c.RevokedByUserId, actor).SetProperty(c => c.RevokeReason, closure), ct);
        await portfolio.Where(a => a.EndedAtUtc == null)
            .ExecuteUpdateAsync(s => s.SetProperty(a => a.EndedAtUtc, now)
                .SetProperty(a => a.EndedByUserId, actor).SetProperty(a => a.EndReason, closure), ct);
        await memberships.Where(m => m.LeftAtUtc == null)
            .ExecuteUpdateAsync(s => s.SetProperty(m => m.LeftAtUtc, now), ct);
        var teams = await _db.SalesTeams.Where(t => t.IsActive && t.SupervisorUserId == id).ToListAsync(ct);
        foreach (var team in teams)
        {
            team.SupervisorUserId = null;
            team.UpdatedAtUtc = now;
        }
        var roles = await _users.GetRolesAsync(user);
        user.IsActive = false;
        user.ProfessionalPositionId = null;
        if (roles.Count > 0) Ensure(await _users.RemoveFromRolesAsync(user, roles));
        Ensure(await _users.UpdateSecurityStampAsync(user));
        AddAudit(actor, id, "User.EmploymentTerminated", new { effectiveAtUtc = now,
            previousRoles = roles, supervisedTeamIds = teams.Select(t => t.Id) });
        await _db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
        return true;
    }

    private static void CheckStamp(ApplicationUser user, string stamp)
    {
        if (string.IsNullOrWhiteSpace(stamp) || user.ConcurrencyStamp != stamp)
            throw new UserAdministrationException("La cuenta cambió. Recarga la ficha antes de guardar.", true);
    }

    private async Task RequireOngoingEmploymentAsync(string id, CancellationToken ct)
    {
        if (await _db.EmploymentTerminations.AnyAsync(t => t.UserId == id, ct))
            throw new UserAdministrationException("La cuenta tiene un cese registrado.", true);
    }

    public async Task<string> CreateAsync(CreateManagedUserRequest request, CancellationToken cancellationToken = default)
    {
        string email = request.Email?.Trim() ?? "";
        if (email.Length > 256 || !new EmailAddressAttribute().IsValid(email))
            throw new UserAdministrationException("Indica un correo válido de hasta 256 caracteres.");
        if (string.IsNullOrEmpty(request.Password) || request.Password.Length > 128)
            throw new UserAdministrationException("Indica una contraseña válida de hasta 128 caracteres.");
        string reason = ValidateReason(request.Reason);
        await using var transaction = await _db.Database.BeginTransactionAsync(cancellationToken);
        await LockAsync(cancellationToken);
        string actor = await RequireAdminAsync(cancellationToken);
        var roles = await ValidateRolesAsync(request.Roles, cancellationToken);
        if (await _users.FindByEmailAsync(email) is not null)
            throw new UserAdministrationException("El correo ya está registrado.");
        var user = new ApplicationUser { Email = email, UserName = email, IsActive = request.IsActive,
            CreatedAtUtc = DateTime.UtcNow };
        Ensure(await _users.CreateAsync(user, request.Password));
        Ensure(await _users.AddToRolesAsync(user, roles));
        AddAudit(actor, user.Id, "User.Created", new { reason, user.IsActive, roles });
        await _db.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return user.Id;
    }

    public async Task<bool> UpdateAsync(UpdateManagedUserRequest request, CancellationToken cancellationToken = default)
    {
        string reason = ValidateReason(request.Reason);
        if (string.IsNullOrWhiteSpace(request.Id) || string.IsNullOrWhiteSpace(request.ExpectedConcurrencyStamp))
            throw new UserAdministrationException("La versión de la cuenta es inválida. Recarga la ficha.", true);
        await using var transaction = await _db.Database.BeginTransactionAsync(cancellationToken);
        await LockAsync(cancellationToken);
        string actor = await RequireAdminAsync(cancellationToken);
        var user = await _users.FindByIdAsync(request.Id);
        if (user is null) return false;
        await RequireOngoingEmploymentAsync(user.Id, cancellationToken);
        if (!string.Equals(user.ConcurrencyStamp, request.ExpectedConcurrencyStamp, StringComparison.Ordinal))
            throw new UserAdministrationException("La cuenta cambió desde que abriste la ficha. Recarga antes de guardar.", true);
        var selected = await ValidateRolesAsync(request.Roles, cancellationToken);
        var before = (await _users.GetRolesAsync(user)).ToArray();
        if (before.Any(r => !Assignable.Contains(r, StringComparer.Ordinal)))
            throw new UserAdministrationException("La cuenta tiene roles fuera del catálogo operativo. Requiere revisión técnica antes de editar.");
        bool wasAdmin = before.Contains(AppRoles.Admin, StringComparer.Ordinal);
        bool remainsAdmin = request.IsActive && selected.Contains(AppRoles.Admin, StringComparer.Ordinal);
        if (actor == user.Id && (!request.IsActive || !selected.Contains(AppRoles.Admin, StringComparer.Ordinal)))
            throw new UserAdministrationException("No puedes desactivar tu cuenta ni retirar tu propio rol Administrador.");
        if (user.IsActive && wasAdmin && !remainsAdmin)
        {
            bool otherAdmin = await (from u in _db.Users.AsNoTracking()
                join ur in _db.UserRoles.AsNoTracking() on u.Id equals ur.UserId
                join r in _db.Roles.AsNoTracking() on ur.RoleId equals r.Id
                where u.Id != user.Id && u.IsActive && r.Name == AppRoles.Admin select u.Id).AnyAsync(cancellationToken);
            if (!otherAdmin) throw new UserAdministrationException("Debe permanecer al menos un administrador activo.");
        }
        bool previousActive = user.IsActive;
        var remove = before.Except(selected, StringComparer.Ordinal).ToArray();
        var add = selected.Except(before, StringComparer.Ordinal).ToArray();
        if (previousActive == request.IsActive && remove.Length == 0 && add.Length == 0)
        { await transaction.CommitAsync(cancellationToken); return true; }
        if (remove.Length > 0) Ensure(await _users.RemoveFromRolesAsync(user, remove));
        if (add.Length > 0) Ensure(await _users.AddToRolesAsync(user, add));
        user.IsActive = request.IsActive;
        // Actualiza también el ConcurrencyStamp mediante el almacén de Identity.
        Ensure(await _users.UpdateAsync(user));
        // Invalidar cookies con roles anteriores y evitar revivir sesiones tras una reactivación.
        Ensure(await _users.UpdateSecurityStampAsync(user));
        AddAudit(actor, user.Id, "User.AccessUpdated", new { reason, previousActive,
            isActive = user.IsActive, previousRoles = before, roles = selected });
        await _db.SaveChangesAsync(cancellationToken);
        await transaction.CommitAsync(cancellationToken);
        return true;
    }

    private async Task<string[]> ValidateRolesAsync(IReadOnlyList<string>? roles, CancellationToken ct)
    {
        if (roles is null || roles.Count is < 1 or > 4 || roles.Any(string.IsNullOrWhiteSpace))
            throw new UserAdministrationException("Selecciona entre uno y cuatro roles operativos.");
        var selected = roles.Distinct(StringComparer.Ordinal).ToArray();
        if (selected.Any(r => !Assignable.Contains(r, StringComparer.Ordinal)))
            throw new UserAdministrationException("Se recibió un rol no permitido.");
        int registered = await _db.Roles.CountAsync(r => r.Name != null && selected.Contains(r.Name), ct);
        if (registered != selected.Length)
            throw new UserAdministrationException("Faltan roles registrados. Ejecuta la preparación de roles antes de asignarlos.");
        return selected;
    }
    private static string ValidateReason(string? value)
    {
        string reason = value?.Trim() ?? "";
        if (reason.Length is < 5 or > 300) throw new UserAdministrationException("El motivo debe tener entre 5 y 300 caracteres.");
        return reason;
    }
    private static void Ensure(IdentityResult result)
    {
        if (result.Succeeded) return;
        if (result.Errors.Any(e => e.Code == "ConcurrencyFailure"))
            throw new UserAdministrationException("Otra operación modificó la cuenta. Recarga la ficha.", true);
        // No guardar ni mostrar valores aportados por validadores externos.
        if (result.Errors.Any(e => e.Code.StartsWith("Password", StringComparison.Ordinal)))
            throw new UserAdministrationException("La contraseña debe cumplir la longitud y complejidad configuradas en el portal.");
        if (result.Errors.Any(e => e.Code is "DuplicateEmail" or "DuplicateUserName"))
            throw new UserAdministrationException("El correo ya está registrado.");
        throw new UserAdministrationException("No se pudo guardar la cuenta. Revisa el correo, los roles y la configuración de Identity.");
    }
    private Task LockAsync(CancellationToken ct) => _db.Database.ExecuteSqlRawAsync("""
        DECLARE @result int;
        EXEC @result = sys.sp_getapplock @Resource=N'PortalPedidos.UserAdministration',
            @LockMode=N'Exclusive', @LockOwner=N'Transaction', @LockTimeout=5000;
        IF @result < 0 THROW 51040, 'No se pudo bloquear la administración de usuarios.', 1;
        """, ct);
    private void AddAudit(string actor, string id, string action, object summary)
        => _db.AuditEvents.Add(new AuditEvent { ActorUserId = actor, ActorType = "User", Action = action,
            EntityType = "ApplicationUser", EntityId = id, OccurredAtUtc = DateTime.UtcNow,
            CorrelationId = Guid.NewGuid(), SummaryJson = JsonSerializer.Serialize(summary) });
}

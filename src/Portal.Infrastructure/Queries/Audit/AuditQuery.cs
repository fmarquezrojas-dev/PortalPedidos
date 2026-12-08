using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Identity;
using Portal.Infrastructure.Queries.Common;
using Microsoft.EntityFrameworkCore;
using Portal.Application.DTOs.Audit;
using Portal.Application.Interfaces.Audit;
using Portal.Application.Interfaces.Security;
using Portal.Infrastructure.Identity;
using Portal.Infrastructure.Persistence;

namespace Portal.Infrastructure.Queries.Audit;

public class AuditQuery : IAuditQuery
{
    private const int PageSize = 20;

    private readonly PortalDbContext _db;
    private readonly ICurrentUser _currentUser;
    private readonly UserManager<ApplicationUser> _userManager;

    public AuditQuery(
        PortalDbContext db,
        ICurrentUser currentUser,
        UserManager<ApplicationUser> userManager)
    {
        _db = db;
        _currentUser = currentUser;
        _userManager = userManager;
    }

    public Task<AuditPageDto> SearchAsync(string? search, int pageNumber,
        CancellationToken cancellationToken = default)
        => SearchAsync(new AuditSearchDto { Search = search, PageNumber = pageNumber }, cancellationToken);

    public async Task<AuditPageDto> SearchAsync(AuditSearchDto filters,
        CancellationToken cancellationToken = default)
    {
        await RequireAuditReaderAsync();
        ArgumentNullException.ThrowIfNull(filters);
        string? search = string.IsNullOrWhiteSpace(filters.Search) ? null : filters.Search.Trim();
        string? module = string.IsNullOrWhiteSpace(filters.Module) ? null : filters.Module.Trim();
        string? action = string.IsNullOrWhiteSpace(filters.EventCode) ? null : filters.EventCode.Trim();
        string? actorType = string.IsNullOrWhiteSpace(filters.ActorType) ? null : filters.ActorType.Trim();
        if (search?.Length > 100 || action?.Length > 80)
            throw new ArgumentException("El texto de búsqueda o acción es demasiado largo.");
        if (module is not null && module is not ("Order" or "Integration" or "CustomerPortfolio" or "SalesTeam" or "User"))
            throw new ArgumentException("El módulo seleccionado no es válido.");
        if (actorType is not null && actorType is not ("User" or "System"))
            throw new ArgumentException("El tipo de responsable no es válido.");
        if (filters.ActorUserId?.Length > 450)
            throw new ArgumentException("El identificador de la cuenta es demasiado largo.");
        string? result = string.IsNullOrWhiteSpace(filters.Result) ? null : filters.Result;
        if (result is not (null or "Completed" or "Pending" or "Error" or "Recorded"))
            throw new ArgumentException("El resultado seleccionado no es válido.");
        var range = PeruDateRange.Bounds(filters.From, filters.To);
        var events = _db.AuditEvents.AsNoTracking();
        if (range.FromUtc.HasValue) events = events.Where(item => item.OccurredAtUtc >= range.FromUtc.Value);
        if (range.UntilUtc.HasValue) events = events.Where(item => item.OccurredAtUtc < range.UntilUtc.Value);
        if (module is not null) events = events.Where(item => item.Action.StartsWith(module + "."));
        if (action is not null) events = events.Where(item => item.Action == action);
        if (actorType is not null) events = events.Where(item => item.ActorType == actorType);
        if (!string.IsNullOrEmpty(filters.ActorUserId))
            events = events.Where(item => item.ActorUserId == filters.ActorUserId);
        if (filters.CorrelationId.HasValue) events = events.Where(item => item.CorrelationId == filters.CorrelationId.Value);
        int pageNumber = filters.PageNumber;

        var query =
            from audit in events
            join user in _db.Users.AsNoTracking()
                on audit.ActorUserId equals user.Id
                into users
            from user in users.DefaultIfEmpty()
            select new AuditListItemDto
            {
                Id = audit.Id,
                CorrelationId = audit.CorrelationId,
                OccurredAtUtc = audit.OccurredAtUtc,
                ActorUserId = audit.ActorUserId,
                ActorEmail = user == null ? null : user.Email,
                ActorType = audit.ActorType,
                Action = audit.Action,
                EntityType = audit.EntityType,
                EntityId = audit.EntityId
            };

        if (search is not null)
        {
            var actionCodes = AuditActions.Known.Where(entry =>
                entry.Value.Label.Contains(search, StringComparison.CurrentCultureIgnoreCase))
                .Select(entry => entry.Key).ToArray();
            bool isEventId = long.TryParse(search.TrimStart('#'), out long eventId);
            bool isTrace = Guid.TryParse(search, out var trace);
            query = query.Where(item =>
                (isTrace && item.CorrelationId == trace) ||
                actionCodes.Contains(item.Action) || (isEventId && item.Id == eventId) ||
                item.Action.Contains(search) ||
                item.EntityType.Contains(search) ||
                item.EntityId.Contains(search) ||
                (item.ActorEmail != null &&
                 item.ActorEmail.Contains(search)));
        }

        var counts = await query.GroupBy(item => new { item.Action, item.ActorType })
            .Select(group => new { group.Key.Action, group.Key.ActorType, Count = group.Count() })
            .ToListAsync(cancellationToken);
        var recent = await query.OrderByDescending(item => item.OccurredAtUtc).ThenByDescending(item => item.Id)
            .Take(8).Select(item => new AuditSample(item.Action, item.ActorType)).ToListAsync(cancellationToken);
        recent.Reverse();
        if (result != null)
        {
            var known = AuditActions.Known.Where(entry => result == "Recorded" || entry.Value.Result == result)
                .Select(entry => entry.Key).ToArray();
            query = result == "Recorded" ? query.Where(item => !known.Contains(item.Action))
                : query.Where(item => known.Contains(item.Action));
        }
        int totalCount = counts.Where(item => result == null || AuditActions.Result(item.Action) == result)
            .Sum(item => item.Count);

        int totalPages = Math.Max(
            1,
            (int)Math.Ceiling(totalCount / (double)PageSize));

        pageNumber = Math.Clamp(
            pageNumber,
            1,
            totalPages);

        var items = await query
            .OrderByDescending(item => item.OccurredAtUtc)
            .ThenByDescending(item => item.Id)
            .Skip((pageNumber - 1) * PageSize)
            .Take(PageSize)
            .ToListAsync(cancellationToken);

        return new AuditPageDto
        {
            Actors = await (from id in _db.AuditEvents.Select(e => e.ActorUserId)
                                .Where(id => id != null).Distinct()
                            join user in _db.Users on id equals user.Id into users
                            from account in users.DefaultIfEmpty()
                            let label = account.Email ?? id!
                            orderby label, id
                            select new AuditActor(id!, label)).ToListAsync(cancellationToken),
            HistoricalActions = await _db.AuditEvents.Select(e => e.Action).Distinct()
                .ToListAsync(cancellationToken),
            Search = search,
            Filters = new AuditSearchDto { Result = result, Search = search, Module = module, EventCode = action,
                ActorType = actorType, ActorUserId = filters.ActorUserId, From = filters.From, To = filters.To,
                CorrelationId = filters.CorrelationId, PageNumber = pageNumber },
            Items = items,
            MatchingCount = counts.Sum(item => item.Count),
            AutomaticCount = counts.Where(item => item.ActorType == "System").Sum(item => item.Count),
            ReviewCount = counts.Where(item => AuditActions.Result(item.Action) is "Error" or "Pending").Sum(item => item.Count),
            Recent = recent,
            TotalCount = totalCount,
            PageNumber = pageNumber,
            PageSize = PageSize
        };
    }

    public async Task<AuditDetailDto?> GetByIdAsync(
        long id,
        CancellationToken cancellationToken = default)
    {
        await RequireAuditReaderAsync();

        var detail = await (
            from audit in _db.AuditEvents.AsNoTracking()
            join user in _db.Users.AsNoTracking()
                on audit.ActorUserId equals user.Id
                into users
            from user in users.DefaultIfEmpty()
            where audit.Id == id
            select new AuditDetailDto
            {
                Id = audit.Id,
                OccurredAtUtc = audit.OccurredAtUtc,
                ActorUserId = audit.ActorUserId,
                ActorEmail = user == null ? null : user.Email,
                ActorType = audit.ActorType,
                Action = audit.Action,
                EntityType = audit.EntityType,
                EntityId = audit.EntityId,
                CorrelationId = audit.CorrelationId,
                SummaryJson = audit.SummaryJson
            })
            .SingleOrDefaultAsync(cancellationToken);
        if (detail != null && detail.CorrelationId != Guid.Empty)
        {
            detail.Related = await _db.AuditEvents.AsNoTracking()
                .Where(item => item.CorrelationId == detail.CorrelationId)
                .OrderByDescending(item => item.OccurredAtUtc).ThenByDescending(item => item.Id)
                .Take(8).Select(item => new AuditListItemDto {
                    Id = item.Id, Action = item.Action, OccurredAtUtc = item.OccurredAtUtc })
                .ToListAsync(cancellationToken);
        }
        return detail;
    }

    private async Task RequireAuditReaderAsync()
    {
        string? userId = _currentUser.UserId;

        if (!_currentUser.IsAuthenticated ||
            string.IsNullOrWhiteSpace(userId))
        {
            throw new UnauthorizedAccessException(
                "Debes iniciar sesión.");
        }

        var user = await _userManager.FindByIdAsync(userId);

        if (user is null ||
            !user.IsActive ||
            !(await _userManager.GetRolesAsync(user)).Intersect(AppRoles.AuditRoles.Split(',')).Any())
        {
            throw new UnauthorizedAccessException(
                "Se requiere una cuenta activa con acceso a auditoría.");
        }
    }
}

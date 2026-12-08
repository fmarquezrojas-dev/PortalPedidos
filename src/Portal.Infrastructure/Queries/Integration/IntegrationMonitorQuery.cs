using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Portal.Application.DTOs.Integration;
using Portal.Application.Interfaces.Integration;
using Portal.Application.Interfaces.Security;
using Portal.Domain.Enums;
using Portal.Infrastructure.Persistence;

namespace Portal.Infrastructure.Queries.Integration;

public sealed class IntegrationMonitorQuery
    : IIntegrationMonitorQuery
{
    private const int PageSize = 20;

    private readonly PortalDbContext _db;
    private readonly ICurrentUser _currentUser;

    public IntegrationMonitorQuery(
        PortalDbContext db,
        ICurrentUser currentUser)
    {
        _db = db;
        _currentUser = currentUser;
    }

    public async Task<IntegrationMonitorPageDto> SearchAsync(
        long? orderNumber,
        IntegrationStatus? status,
        int pageNumber,
        CancellationToken cancellationToken = default)
    {
        RequireAccess();

        if (orderNumber.HasValue && orderNumber.Value < 1)
        {
            throw new ArgumentOutOfRangeException(
                nameof(orderNumber));
        }

        if (status.HasValue && !Enum.IsDefined(status.Value))
        {
            throw new ArgumentOutOfRangeException(nameof(status));
        }

        var query = BuildQuery(DateTime.UtcNow);

        if (orderNumber.HasValue)
        {
            query = query.Where(
                item => item.PublicNumber == orderNumber.Value);
        }

        var counts = await query.GroupBy(item => item.Status)
            .Select(group => new { Status = group.Key, Count = group.Count() })
            .ToDictionaryAsync(row => row.Status, row => row.Count, cancellationToken);
        int matchingCount = counts.Values.Sum();
        int totalCount = status.HasValue ? counts.GetValueOrDefault(status.Value) : matchingCount;
        if (status.HasValue)
        {
            query = query.Where(
                item => item.Status == status.Value);
        }

        int totalPages = Math.Max(
            1,
            (int)Math.Ceiling((double)totalCount / PageSize));

        pageNumber = Math.Clamp(
            pageNumber,
            1,
            totalPages);

        var items = await query
            .OrderByDescending(item => item.CreatedAtUtc)
            .ThenByDescending(item => item.MessageId)
            .Skip((pageNumber - 1) * PageSize)
            .Take(PageSize)
            .ToListAsync(cancellationToken);

        return new IntegrationMonitorPageDto
        {
            OrderNumber = orderNumber,
            Status = status,
            Items = items,
            MatchingCount = matchingCount,
            SucceededCount = counts.GetValueOrDefault(IntegrationStatus.Succeeded),
            ReviewCount = counts.GetValueOrDefault(IntegrationStatus.DeadLetter),
            TotalCount = totalCount,
            PageNumber = pageNumber,
            PageSize = PageSize
        };
    }

    public async Task<OperationalAttention> GetAttentionAsync(
        long? orderNumber, AttentionCategory? category, int pageNumber,
        CancellationToken cancellationToken = default)
    {
        RequireAccess();
        DateTime now = DateTime.UtcNow;
        var classified = BuildQuery(now).Where(item => item.Category.HasValue);
        if (orderNumber.HasValue)
        {
            classified = classified.Where(item => item.PublicNumber == orderNumber.Value);
        }

        var counts = await classified.GroupBy(row => row.Category!.Value)
            .Select(group => new { Category = group.Key, Count = group.Count() })
            .ToDictionaryAsync(row => row.Category, row => row.Count, cancellationToken);
        int total = category.HasValue ? counts.GetValueOrDefault(category.Value) : counts.Values.Sum();
        int pages = Math.Max(1, (int)Math.Ceiling((double)total / PageSize));
        pageNumber = Math.Clamp(pageNumber, 1, pages);
        if (category.HasValue)
        {
            classified = classified.Where(row => row.Category == category.Value);
        }

        var items = await classified.OrderBy(row => row.Category)
            .ThenBy(row => row.CreatedAtUtc).ThenBy(row => row.MessageId)
            .Skip((pageNumber - 1) * PageSize).Take(PageSize)
            .Select(row => new OperationalItem(
                row.MessageId, row.PublicNumber, row.CustomerName, row.Status,
                row.Category!.Value, row.CreatedAtUtc,
                _db.IntegrationAttempts.Where(a => a.MessageId == row.MessageId &&
                        (a.Operation == "Submit" || a.Operation == "Lookup"))
                    .OrderByDescending(a => a.AttemptNumber)
                    .Select(a => (DateTime?)a.StartedAtUtc).FirstOrDefault(),
                row.NextAttemptAtUtc, row.LeaseUntilUtc, row.CompletedAtUtc,
                row.LastErrorCode, row.ExternalOrderId, row.DevelopmentScenario))
            .ToListAsync(cancellationToken);
        var catalog = await _db.CatalogSyncStates.AsNoTracking()
            .SingleOrDefaultAsync(state => state.Id == 1, cancellationToken);

        return new OperationalAttention(now, orderNumber, category, counts, total, pageNumber, pages, items, catalog);
    }

    public async Task<IntegrationMonitorDetailDto?> GetByIdAsync(
        Guid messageId,
        CancellationToken cancellationToken = default)
    {
        RequireAccess();

        var message = await BuildQuery(DateTime.UtcNow)
            .SingleOrDefaultAsync(
                item => item.MessageId == messageId,
                cancellationToken);

        if (message is null)
        {
            return null;
        }

        var attempts = await _db.IntegrationAttempts
            .AsNoTracking()
            .Where(item => item.MessageId == messageId)
            .OrderByDescending(item => item.AttemptNumber)
            .ThenByDescending(item => item.Id)
            .Take(50)
            .Select(item => new IntegrationAttemptItemDto
            {
                AttemptNumber = item.AttemptNumber,
                Operation = item.Operation,
                StartedAtUtc = item.StartedAtUtc,
                FinishedAtUtc = item.FinishedAtUtc,
                HttpStatus = item.HttpStatus,
                ResultCode = item.ResultCode,
                ErrorSummary = item.ErrorSummary,
                DurationMs = item.DurationMs,
                CorrelationId = item.CorrelationId
            })
            .ToListAsync(cancellationToken);

        return new IntegrationMonitorDetailDto
        {
            Message = message,
            Attempts = attempts
        };
    }

    private IQueryable<IntegrationMonitorItemDto> BuildQuery(DateTime now)
    {
        var cutoff = now - OperationalThresholds.PendingWarningAge;
        var global = _currentUser.CanViewAllIntegrations;
        var userId = _currentUser.UserId;
        return
            from message in _db.OutboxMessages.AsNoTracking()
            join order in _db.SalesOrders.AsNoTracking()
                on message.OrderId equals order.Id
            where global || order.OwnerUserId == userId
            select new IntegrationMonitorItemDto
            {
                MessageId = message.Id,
                DevelopmentScenario = message.DevelopmentScenario,
                Category = message.Status == IntegrationStatus.Rejected || message.Status == IntegrationStatus.Succeeded ? null
                    : message.Status == IntegrationStatus.DeadLetter ? AttentionCategory.Review
                    : message.Status == IntegrationStatus.Unknown ? AttentionCategory.Uncertain
                    : message.Status == IntegrationStatus.Processing &&
                        (message.LeaseUntilUtc == null || message.LeaseUntilUtc <= now) ? AttentionCategory.ExpiredLease
                    : message.CreatedAtUtc < cutoff ? AttentionCategory.Delayed
                    : AttentionCategory.Monitoring,
                OrderId = order.Id,
                PublicNumber = order.PublicNumber,
                CustomerName = order.CustomerName,
                Status = message.Status,
                AttemptCount = message.AttemptCount,
                RecordedHttpAttempts = _db.IntegrationAttempts.Count(attempt =>
                    attempt.MessageId == message.Id &&
                    (attempt.Operation == "Submit" || attempt.Operation == "Lookup")),
                RecoveryCycle = message.RecoveryCycle,
                CreatedAtUtc = message.CreatedAtUtc,
                NextAttemptAtUtc = message.NextAttemptAtUtc,
                LeaseUntilUtc = message.LeaseUntilUtc,
                CompletedAtUtc = message.CompletedAtUtc,
                LastErrorCode = message.LastErrorCode,
                ExternalOrderId = order.ExternalOrderId
            };
    }

    private void RequireAccess()
    {
        if (!_currentUser.IsAuthenticated ||
            string.IsNullOrEmpty(_currentUser.UserId) || !_currentUser.CanViewIntegrations)
        {
            throw new UnauthorizedAccessException(
                "No tienes permiso para consultar las integraciones.");
        }
    }
}

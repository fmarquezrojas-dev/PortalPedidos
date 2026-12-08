using System;
using System.Collections.Generic;

namespace Portal.Application.DTOs.Audit;

public class AuditListItemDto
{
    public long Id { get; set; }
    public Guid CorrelationId { get; set; }

    public DateTime OccurredAtUtc { get; set; }

    public string? ActorUserId { get; set; }

    public string? ActorEmail { get; set; }

    public string ActorType { get; set; } = string.Empty;

    public string Action { get; set; } = string.Empty;

    public string EntityType { get; set; } = string.Empty;

    public string EntityId { get; set; } = string.Empty;
}

public class AuditPageDto
{
    public string? Search { get; set; }

    public AuditSearchDto Filters { get; set; } = new();

    public IReadOnlyList<AuditListItemDto> Items { get; set; }
        = Array.Empty<AuditListItemDto>();

    public int MatchingCount { get; set; }
    public int AutomaticCount { get; set; }
    public int ReviewCount { get; set; }
    public IReadOnlyList<AuditSample> Recent { get; set; } = Array.Empty<AuditSample>();
    public IReadOnlyList<AuditActor> Actors { get; set; } = Array.Empty<AuditActor>();
    public IReadOnlyList<string> HistoricalActions { get; set; } = Array.Empty<string>();

    public int TotalCount { get; set; }

    public int PageNumber { get; set; } = 1;

    public int PageSize { get; set; } = 20;

    public int TotalPages => Math.Max(
        1,
        (int)Math.Ceiling(TotalCount / (double)PageSize));

    public bool HasPreviousPage => PageNumber > 1;

    public bool HasNextPage => PageNumber < TotalPages;
}

public sealed record AuditSample(string Action, string ActorType);
public sealed record AuditActor(string Id, string Label);

public class AuditDetailDto : AuditListItemDto
{
    public IReadOnlyList<AuditListItemDto> Related { get; set; } = Array.Empty<AuditListItemDto>();

    public string SummaryJson { get; set; } = "{}";
}

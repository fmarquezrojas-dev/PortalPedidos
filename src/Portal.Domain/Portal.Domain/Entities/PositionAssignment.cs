namespace Portal.Domain.Entities;

public sealed class PositionAssignment
{
    public Guid Id { get; set; } = Guid.NewGuid();
    public string UserId { get; set; } = "";
    public int PositionId { get; set; }
    public ProfessionalPosition Position { get; set; } = null!;
    // Un cargo importado puede carecer de un evento de alta.
    public DateTime? AssignedAtUtc { get; set; }
    public string? AssignedByUserId { get; set; }
    public DateTime? EndedAtUtc { get; set; }
    public string? EndedByUserId { get; set; }
    public string? EndReason { get; set; }
}

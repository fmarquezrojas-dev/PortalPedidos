namespace Portal.Domain.Entities;

public sealed class EmploymentTermination
{
    public string UserId { get; set; } = "";
    public DateTime EffectiveAtUtc { get; set; }
    public string RecordedByUserId { get; set; } = "";
    public string Reason { get; set; } = "";
}

namespace Portal.Domain.Entities;

public sealed class ProfessionalPosition
{
    public int Id { get; set; }
    public string Area { get; set; } = string.Empty;
    public string Title { get; set; } = string.Empty;
    public string? ExpectedRole { get; set; }
    public string? Operations { get; set; }
    public string? Scope { get; set; }
    public string? Pending { get; set; }
    public string? OccupationCode { get; set; }
    public string Function { get; set; } = string.Empty;
}

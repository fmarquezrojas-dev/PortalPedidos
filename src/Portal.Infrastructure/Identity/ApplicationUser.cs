using System;
using Microsoft.AspNetCore.Identity;
using Portal.Domain.Entities;

namespace Portal.Infrastructure.Identity;

public class ApplicationUser : IdentityUser
{
    public bool IsActive { get; set; } = true;
    public int? ProfessionalPositionId { get; set; }
    public ProfessionalPosition? ProfessionalPosition { get; set; }

    public DateTime CreatedAtUtc { get; set; } = DateTime.UtcNow;
}

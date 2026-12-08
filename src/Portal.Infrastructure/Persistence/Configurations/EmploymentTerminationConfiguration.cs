using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;

namespace Portal.Infrastructure.Persistence.Configurations;

public sealed class EmploymentTerminationConfiguration : IEntityTypeConfiguration<EmploymentTermination>
{
    public void Configure(EntityTypeBuilder<EmploymentTermination> builder)
    {
        builder.HasKey(t => t.UserId);
        builder.HasOne<ApplicationUser>().WithOne().HasForeignKey<EmploymentTermination>(t => t.UserId).OnDelete(DeleteBehavior.Restrict);
        builder.HasOne<ApplicationUser>().WithMany().HasForeignKey(t => t.RecordedByUserId).OnDelete(DeleteBehavior.Restrict);
        builder.Property(t => t.Reason).HasMaxLength(300);
    }
}

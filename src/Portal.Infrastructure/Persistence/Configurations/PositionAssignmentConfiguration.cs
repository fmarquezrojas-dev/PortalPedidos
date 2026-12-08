using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;

namespace Portal.Infrastructure.Persistence.Configurations;

public sealed class PositionAssignmentConfiguration : IEntityTypeConfiguration<PositionAssignment>
{
    public void Configure(EntityTypeBuilder<PositionAssignment> builder)
    {
        builder.ToTable("PositionAssignments", table => table.HasCheckConstraint("CK_PositionAssignments_Closure",
            "([EndedAtUtc] IS NULL AND [EndedByUserId] IS NULL AND [EndReason] IS NULL) OR " +
            "([EndedAtUtc] IS NOT NULL AND [EndedByUserId] IS NOT NULL AND [EndReason] IS NOT NULL AND " +
            "([AssignedAtUtc] IS NULL OR [EndedAtUtc] >= [AssignedAtUtc]))"));
        builder.HasIndex(a => new { a.UserId, a.PositionId }).IsUnique().HasFilter("[EndedAtUtc] IS NULL");
        builder.HasOne<ApplicationUser>().WithMany().HasForeignKey(a => a.UserId).OnDelete(DeleteBehavior.Restrict);
        builder.HasOne<ApplicationUser>().WithMany().HasForeignKey(a => a.AssignedByUserId).OnDelete(DeleteBehavior.Restrict);
        builder.HasOne<ApplicationUser>().WithMany().HasForeignKey(a => a.EndedByUserId).OnDelete(DeleteBehavior.Restrict);
        builder.HasOne(a => a.Position).WithMany().HasForeignKey(a => a.PositionId).OnDelete(DeleteBehavior.Restrict);
        builder.Property(a => a.EndReason).HasMaxLength(300);
    }
}

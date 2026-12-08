using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Portal.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class TrackEmploymentAssignments : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AlterColumn<string>(
                name: "SupervisorUserId",
                table: "SalesTeams",
                type: "nvarchar(450)",
                maxLength: 450,
                nullable: true,
                oldClrType: typeof(string),
                oldType: "nvarchar(450)",
                oldMaxLength: 450);

            migrationBuilder.CreateTable(
                name: "EmploymentTerminations",
                columns: table => new
                {
                    UserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    EffectiveAtUtc = table.Column<DateTime>(type: "datetime2(3)", nullable: false),
                    RecordedByUserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    Reason = table.Column<string>(type: "nvarchar(300)", maxLength: 300, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_EmploymentTerminations", x => x.UserId);
                    table.ForeignKey(
                        name: "FK_EmploymentTerminations_AspNetUsers_RecordedByUserId",
                        column: x => x.RecordedByUserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_EmploymentTerminations_AspNetUsers_UserId",
                        column: x => x.UserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateTable(
                name: "PositionAssignments",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uniqueidentifier", nullable: false),
                    UserId = table.Column<string>(type: "nvarchar(450)", nullable: false),
                    PositionId = table.Column<int>(type: "int", nullable: false),
                    AssignedAtUtc = table.Column<DateTime>(type: "datetime2(3)", nullable: true),
                    AssignedByUserId = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    EndedAtUtc = table.Column<DateTime>(type: "datetime2(3)", nullable: true),
                    EndedByUserId = table.Column<string>(type: "nvarchar(450)", nullable: true),
                    EndReason = table.Column<string>(type: "nvarchar(300)", maxLength: 300, nullable: true)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_PositionAssignments", x => x.Id);
                    table.CheckConstraint("CK_PositionAssignments_Closure", "([EndedAtUtc] IS NULL AND [EndedByUserId] IS NULL AND [EndReason] IS NULL) OR ([EndedAtUtc] IS NOT NULL AND [EndedByUserId] IS NOT NULL AND [EndReason] IS NOT NULL AND ([AssignedAtUtc] IS NULL OR [EndedAtUtc] >= [AssignedAtUtc]))");
                    table.ForeignKey(
                        name: "FK_PositionAssignments_AspNetUsers_AssignedByUserId",
                        column: x => x.AssignedByUserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PositionAssignments_AspNetUsers_EndedByUserId",
                        column: x => x.EndedByUserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PositionAssignments_AspNetUsers_UserId",
                        column: x => x.UserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                    table.ForeignKey(
                        name: "FK_PositionAssignments_ProfessionalPositions_PositionId",
                        column: x => x.PositionId,
                        principalTable: "ProfessionalPositions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Restrict);
                });

            migrationBuilder.CreateIndex(
                name: "IX_EmploymentTerminations_RecordedByUserId",
                table: "EmploymentTerminations",
                column: "RecordedByUserId");

            migrationBuilder.CreateIndex(
                name: "IX_PositionAssignments_AssignedByUserId",
                table: "PositionAssignments",
                column: "AssignedByUserId");

            migrationBuilder.CreateIndex(
                name: "IX_PositionAssignments_EndedByUserId",
                table: "PositionAssignments",
                column: "EndedByUserId");

            migrationBuilder.CreateIndex(
                name: "IX_PositionAssignments_PositionId",
                table: "PositionAssignments",
                column: "PositionId");

            migrationBuilder.CreateIndex(
                name: "IX_PositionAssignments_UserId_PositionId",
                table: "PositionAssignments",
                columns: new[] { "UserId", "PositionId" },
                unique: true,
                filter: "[EndedAtUtc] IS NULL");

            migrationBuilder.Sql("""
                INSERT INTO dbo.PositionAssignments (Id, UserId, PositionId, AssignedAtUtc, AssignedByUserId)
                SELECT NEWID(), u.Id, u.ProfessionalPositionId, e.OccurredAtUtc, e.ActorUserId
                FROM dbo.AspNetUsers AS u
                OUTER APPLY (
                    SELECT TOP (1) a.OccurredAtUtc, a.ActorUserId
                    FROM dbo.AuditEvents AS a
                    WHERE a.EntityType = 'ApplicationUser' AND a.EntityId = u.Id
                      AND a.Action = 'User.PositionUpdated'
                      AND TRY_CONVERT(int, JSON_VALUE(a.SummaryJson, '$.positionId')) = u.ProfessionalPositionId
                    ORDER BY a.OccurredAtUtc DESC, a.Id DESC
                ) AS e
                WHERE u.ProfessionalPositionId IS NOT NULL;
                """);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropTable(
                name: "EmploymentTerminations");

            migrationBuilder.DropTable(
                name: "PositionAssignments");

            migrationBuilder.AlterColumn<string>(
                name: "SupervisorUserId",
                table: "SalesTeams",
                type: "nvarchar(450)",
                maxLength: 450,
                nullable: false,
                defaultValue: "",
                oldClrType: typeof(string),
                oldType: "nvarchar(450)",
                oldMaxLength: 450,
                oldNullable: true);
        }
    }
}

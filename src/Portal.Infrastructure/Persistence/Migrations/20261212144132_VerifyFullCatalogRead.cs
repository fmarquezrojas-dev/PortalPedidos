using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Portal.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class VerifyFullCatalogRead : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<DateTime>(
                name: "InventoryAnchorUtc",
                table: "CatalogSyncStates",
                type: "datetime2(3)",
                nullable: true);

            migrationBuilder.AddColumn<DateTime>(
                name: "LastObservedAtUtc",
                table: "CatalogSyncStates",
                type: "datetime2(3)",
                nullable: true);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropColumn(
                name: "InventoryAnchorUtc",
                table: "CatalogSyncStates");

            migrationBuilder.DropColumn(
                name: "LastObservedAtUtc",
                table: "CatalogSyncStates");
        }
    }
}

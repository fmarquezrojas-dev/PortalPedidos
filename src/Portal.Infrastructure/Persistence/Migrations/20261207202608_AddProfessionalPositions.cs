using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace Portal.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class AddProfessionalPositions : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<int>(
                name: "ProfessionalPositionId",
                table: "AspNetUsers",
                type: "int",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "ProfessionalPositions",
                columns: table => new
                {
                    Id = table.Column<int>(type: "int", nullable: false),
                    Area = table.Column<string>(type: "nvarchar(100)", maxLength: 100, nullable: false),
                    Title = table.Column<string>(type: "nvarchar(120)", maxLength: 120, nullable: false),
                    Function = table.Column<string>(type: "nvarchar(350)", maxLength: 350, nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_ProfessionalPositions", x => x.Id);
                });

            migrationBuilder.InsertData(
                table: "ProfessionalPositions",
                columns: new[] { "Id", "Area", "Function", "Title" },
                values: new object[,]
                {
                    { 1, "Gestión comercial", "Gestiona la cartera de clientes, desarrolla oportunidades, prepara propuestas y negocia el cierre de ventas.", "Ejecutivo de cuentas corporativas" },
                    { 2, "Preventa e ingeniería de soluciones", "Evalúa requisitos técnicos, diseña la solución propuesta y dirige demostraciones o pruebas de concepto.", "Arquitecto de soluciones" },
                    { 3, "Consultoría funcional", "Analiza los procesos del cliente, identifica necesidades y valida los requisitos con las personas involucradas.", "Analista de negocio" },
                    { 4, "Servicios profesionales", "Instala y configura soluciones, ejecuta migraciones y transfiere conocimientos al equipo del cliente.", "Ingeniero de implementación" },
                    { 5, "Entrega de servicios", "Coordina al equipo, gestiona dependencias y da seguimiento a los compromisos de entrega con el cliente.", "Responsable de entrega de servicios" }
                });

            migrationBuilder.CreateIndex(
                name: "IX_AspNetUsers_ProfessionalPositionId",
                table: "AspNetUsers",
                column: "ProfessionalPositionId");

            migrationBuilder.CreateIndex(
                name: "IX_ProfessionalPositions_Area_Title",
                table: "ProfessionalPositions",
                columns: new[] { "Area", "Title" },
                unique: true);

            migrationBuilder.AddForeignKey(
                name: "FK_AspNetUsers_ProfessionalPositions_ProfessionalPositionId",
                table: "AspNetUsers",
                column: "ProfessionalPositionId",
                principalTable: "ProfessionalPositions",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_AspNetUsers_ProfessionalPositions_ProfessionalPositionId",
                table: "AspNetUsers");

            migrationBuilder.DropTable(
                name: "ProfessionalPositions");

            migrationBuilder.DropIndex(
                name: "IX_AspNetUsers_ProfessionalPositionId",
                table: "AspNetUsers");

            migrationBuilder.DropColumn(
                name: "ProfessionalPositionId",
                table: "AspNetUsers");
        }
    }
}

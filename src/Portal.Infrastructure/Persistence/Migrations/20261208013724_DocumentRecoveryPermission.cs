using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Portal.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class DocumentRecoveryPermission : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 11,
                column: "Operations",
                value: "Consultar monitor, atención operativa y detalle de intentos. Recuperar exige el permiso específico de RecuperacionERP, también incluido en Operador y Administrador. El motivo queda en auditoría.");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 11,
                column: "Operations",
                value: "Consultar monitor, atención operativa y detalle de intentos. Recuperar exige autorización adicional de Operador o Administrador, motivo y registro de auditoría.");
        }
    }
}

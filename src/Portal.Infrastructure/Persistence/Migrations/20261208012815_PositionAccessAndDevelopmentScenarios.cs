using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

#pragma warning disable CA1814 // Prefer jagged arrays over multidimensional

namespace Portal.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class PositionAccessAndDevelopmentScenarios : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "ExpectedRole",
                table: "ProfessionalPositions",
                type: "nvarchar(100)",
                maxLength: 100,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "OccupationCode",
                table: "ProfessionalPositions",
                type: "nvarchar(12)",
                maxLength: 12,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Operations",
                table: "ProfessionalPositions",
                type: "nvarchar(450)",
                maxLength: 450,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Pending",
                table: "ProfessionalPositions",
                type: "nvarchar(250)",
                maxLength: 250,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "Scope",
                table: "ProfessionalPositions",
                type: "nvarchar(250)",
                maxLength: 250,
                nullable: true);

            migrationBuilder.AddColumn<string>(
                name: "DevelopmentScenario",
                table: "OutboxMessages",
                type: "nvarchar(60)",
                maxLength: 60,
                nullable: true);

            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 1,
                columns: new[] { "ExpectedRole", "OccupationCode", "Operations", "Pending", "Scope" },
                values: new object[] { "Vendedor", "41-4011.00", "Consultar cartera, preparar, editar, cancelar y enviar pedidos.", "Registro de oportunidades y propuestas.", "Cartera propia y suplencias vigentes. Escritura sobre pedidos propios." });

            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 2,
                columns: new[] { "ExpectedRole", "OccupationCode", "Operations", "Pending", "Scope" },
                values: new object[] { null, "41-9031.00", "Consultar productos, precios y stock en Catálogo.", "Registro de diseños y pruebas de concepto.", "Catálogo compartido de la instalación." });

            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 3,
                columns: new[] { "ExpectedRole", "OccupationCode", "Operations", "Pending", "Scope" },
                values: new object[] { "ConsultaPedidosPropios", "13-1111.00", "Consultar, abrir e imprimir pedidos.", "Registro de requisitos y validaciones del cliente.", "Pedidos de su titularidad." });

            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 4,
                columns: new[] { "ExpectedRole", "OccupationCode", "Operations", "Pending", "Scope" },
                values: new object[] { "DiagnosticoERP", "15-1211.00", "Consultar el monitor y el historial de intentos para diagnosticar la integración.", "Despliegues y migraciones desde el portal.", "Integraciones de la instalación, en lectura." });

            migrationBuilder.UpdateData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 5,
                columns: new[] { "ExpectedRole", "OccupationCode", "Operations", "Pending", "Scope" },
                values: new object[] { "SeguimientoOperativo", "13-1082.00", "Consultar la bandeja operativa y el detalle de incidencias.", "Hitos de entrega y asignación independiente de responsables.", "Operaciones de pedidos de su titularidad." });

            migrationBuilder.InsertData(
                table: "ProfessionalPositions",
                columns: new[] { "Id", "Area", "ExpectedRole", "Function", "OccupationCode", "Operations", "Pending", "Scope", "Title" },
                values: new object[,]
                {
                    { 6, "Dirección", "GerenciaComercial", "Revisa indicadores y resultados comerciales para evaluar el desempeño de la empresa.", "11-1011.00", "Consultar cantidades e importes por estado y moneda en Resultados comerciales.", "Indicadores de margen y rentabilidad.", "Todos los pedidos de la instalación, en forma agregada.", "Gerente general" },
                    { 7, "Comercial", "SupervisorComercial", "Supervisa vendedores, distribución de cartera y avance de pedidos.", "11-2022.00", "Consultar equipos, cartera y pedidos. Gestionar integrantes de sus equipos activos.", null, "Equipos bajo su supervisión y pedidos propios.", "Jefe comercial" },
                    { 8, "Logística", "ConsultaPedidosPropios", "Revisa pedidos para coordinar la preparación y el despacho de mercancía.", "11-3071.00", "Consultar, abrir e imprimir pedidos para su atención.", "Asignación de despacho independiente del titular y registro de entregas.", "Pedidos de su titularidad.", "Coordinador de logística y despacho" },
                    { 9, "Operaciones", "SeguimientoOperativo", "Da seguimiento a las incidencias y los plazos de atención de las operaciones a su cargo.", "11-1021.00", "Consultar pendientes, incidencias e intentos en el monitor y en Atención operativa.", "Asignación de incidencias por unidad operativa.", "Operaciones de pedidos de su titularidad.", "Jefe de operaciones" },
                    { 10, "Administración", "ConsultaPedidosPropios", "Contrasta los datos del pedido con su documentación de respaldo.", "43-9061.00", "Consultar cabecera, líneas e impresión del pedido para el cotejo documental.", "Adjuntar documentos o registrar su conformidad.", "Pedidos de su titularidad.", "Analista administrativo" },
                    { 11, "Tecnología", "DiagnosticoERP", "Investiga errores de intercambio de datos y verifica el estado de los envíos al ERP.", "15-1211.00", "Consultar monitor, atención operativa y detalle de intentos. Recuperar exige autorización adicional de Operador o Administrador, motivo y registro de auditoría.", null, "Integraciones de la instalación.", "Analista de integraciones ERP" },
                    { 12, "Control interno", "Auditor", "Examina eventos y correlaciones para reconstruir la trazabilidad de las operaciones.", "13-2011.00", "Buscar eventos y consultar su detalle e historial relacionado en Auditoría.", null, "Historial de la instalación, en lectura.", "Auditor interno" },
                    { 13, "TI", "Administrador", "Gestiona cuentas y asignaciones de acceso por autorización expresa.", "15-1244.00", "Crear y editar cuentas, asignar roles y cargos, registrar bajas y administrar equipos.", "Edición de la configuración técnica desde la interfaz.", "Instalación completa con rol Administrador explícito.", "Administrador del portal" }
                });

            migrationBuilder.CreateIndex(
                name: "IX_OutboxMessages_DevelopmentScenario",
                table: "OutboxMessages",
                column: "DevelopmentScenario",
                unique: true,
                filter: "[DevelopmentScenario] IS NOT NULL");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_OutboxMessages_DevelopmentScenario",
                table: "OutboxMessages");

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 6);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 7);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 8);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 9);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 10);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 11);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 12);

            migrationBuilder.DeleteData(
                table: "ProfessionalPositions",
                keyColumn: "Id",
                keyValue: 13);

            migrationBuilder.DropColumn(
                name: "ExpectedRole",
                table: "ProfessionalPositions");

            migrationBuilder.DropColumn(
                name: "OccupationCode",
                table: "ProfessionalPositions");

            migrationBuilder.DropColumn(
                name: "Operations",
                table: "ProfessionalPositions");

            migrationBuilder.DropColumn(
                name: "Pending",
                table: "ProfessionalPositions");

            migrationBuilder.DropColumn(
                name: "Scope",
                table: "ProfessionalPositions");

            migrationBuilder.DropColumn(
                name: "DevelopmentScenario",
                table: "OutboxMessages");
        }
    }
}

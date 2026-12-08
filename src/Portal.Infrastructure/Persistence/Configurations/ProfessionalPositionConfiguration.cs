using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;
using Portal.Domain.Entities;
using Portal.Infrastructure.Identity;

namespace Portal.Infrastructure.Persistence.Configurations;

public sealed class ProfessionalPositionConfiguration : IEntityTypeConfiguration<ProfessionalPosition>
{
    public void Configure(EntityTypeBuilder<ProfessionalPosition> builder)
    {
        builder.ToTable("ProfessionalPositions");
        builder.Property(p => p.Id).ValueGeneratedNever();
        builder.Property(p => p.Area).HasMaxLength(100).IsRequired();
        builder.Property(p => p.Title).HasMaxLength(120).IsRequired();
        builder.Property(p => p.Function).HasMaxLength(350).IsRequired();
        builder.Property(p => p.ExpectedRole).HasMaxLength(100);
        builder.Property(p => p.Operations).HasMaxLength(450);
        builder.Property(p => p.Scope).HasMaxLength(250);
        builder.Property(p => p.Pending).HasMaxLength(250);
        builder.Property(p => p.OccupationCode).HasMaxLength(12);
        builder.HasIndex(p => new { p.Area, p.Title }).IsUnique();
        builder.HasMany<ApplicationUser>().WithOne(u => u.ProfessionalPosition)
            .HasForeignKey(u => u.ProfessionalPositionId).OnDelete(DeleteBehavior.Restrict);
        builder.HasData(
            Position(1, "Gestión comercial", "Ejecutivo de cuentas corporativas",
                "Gestiona la cartera de clientes, desarrolla oportunidades, prepara propuestas y negocia el cierre de ventas.",
                AppRoles.Seller, "Consultar cartera, preparar, editar, cancelar y enviar pedidos.",
                "Cartera propia y suplencias vigentes. Escritura sobre pedidos propios.", "Registro de oportunidades y propuestas.", "41-4011.00"),
            Position(2, "Preventa e ingeniería de soluciones", "Arquitecto de soluciones",
                "Evalúa requisitos técnicos, diseña la solución propuesta y dirige demostraciones o pruebas de concepto.",
                null, "Consultar productos, precios y stock en Catálogo.",
                "Catálogo compartido de la instalación.", "Registro de diseños y pruebas de concepto.", "41-9031.00"),
            Position(3, "Consultoría funcional", "Analista de negocio",
                "Analiza los procesos del cliente, identifica necesidades y valida los requisitos con las personas involucradas.",
                AppRoles.AssignedOrderReader, "Consultar, abrir e imprimir pedidos.",
                "Pedidos de su titularidad.", "Registro de requisitos y validaciones del cliente.", "13-1111.00"),
            Position(4, "Servicios profesionales", "Ingeniero de implementación",
                "Instala y configura soluciones, ejecuta migraciones y transfiere conocimientos al equipo del cliente.",
                AppRoles.IntegrationReader, "Consultar el monitor y el historial de intentos para diagnosticar la integración.",
                "Integraciones de la instalación, en lectura.", "Despliegues y migraciones desde el portal.", "15-1211.00"),
            Position(5, "Entrega de servicios", "Responsable de entrega de servicios",
                "Coordina al equipo, gestiona dependencias y da seguimiento a los compromisos de entrega con el cliente.",
                AppRoles.OperationsReader, "Consultar la bandeja operativa y el detalle de incidencias.",
                "Operaciones de pedidos de su titularidad.", "Hitos de entrega y asignación independiente de responsables.", "13-1082.00"),
            Position(6, "Dirección", "Gerente general",
                "Revisa indicadores y resultados comerciales para evaluar el desempeño de la empresa.",
                AppRoles.CommercialManagement, "Consultar cantidades e importes por estado y moneda en Resultados comerciales.",
                "Todos los pedidos de la instalación, en forma agregada.", "Indicadores de margen y rentabilidad.", "11-1011.00"),
            Position(7, "Comercial", "Jefe comercial",
                "Supervisa vendedores, distribución de cartera y avance de pedidos.",
                AppRoles.SalesSupervisor, "Consultar equipos, cartera y pedidos. Gestionar integrantes de sus equipos activos.",
                "Equipos bajo su supervisión y pedidos propios.", null, "11-2022.00"),
            Position(8, "Logística", "Coordinador de logística y despacho",
                "Revisa pedidos para coordinar la preparación y el despacho de mercancía.",
                AppRoles.AssignedOrderReader, "Consultar, abrir e imprimir pedidos para su atención.",
                "Pedidos de su titularidad.", "Asignación de despacho independiente del titular y registro de entregas.", "11-3071.00"),
            Position(9, "Operaciones", "Jefe de operaciones",
                "Da seguimiento a las incidencias y los plazos de atención de las operaciones a su cargo.",
                AppRoles.OperationsReader, "Consultar pendientes, incidencias e intentos en el monitor y en Atención operativa.",
                "Operaciones de pedidos de su titularidad.", "Asignación de incidencias por unidad operativa.", "11-1021.00"),
            Position(10, "Administración", "Analista administrativo",
                "Contrasta los datos del pedido con su documentación de respaldo.",
                AppRoles.AssignedOrderReader, "Consultar cabecera, líneas e impresión del pedido para el cotejo documental.",
                "Pedidos de su titularidad.", "Adjuntar documentos o registrar su conformidad.", "43-9061.00"),
            Position(11, "Tecnología", "Analista de integraciones ERP",
                "Investiga errores de intercambio de datos y verifica el estado de los envíos al ERP.",
                AppRoles.IntegrationReader, "Consultar monitor, atención operativa y detalle de intentos. Recuperar exige el permiso específico de RecuperacionERP, también incluido en Operador y Administrador. El motivo queda en auditoría.",
                "Integraciones de la instalación.", null, "15-1211.00"),
            Position(12, "Control interno", "Auditor interno",
                "Examina eventos y correlaciones para reconstruir la trazabilidad de las operaciones.",
                AppRoles.Auditor, "Buscar eventos y consultar su detalle e historial relacionado en Auditoría.",
                "Historial de la instalación, en lectura.", null, "13-2011.00"),
            Position(13, "TI", "Administrador del portal",
                "Gestiona cuentas y asignaciones de acceso por autorización expresa.",
                AppRoles.Admin, "Crear y editar cuentas, asignar roles y cargos, registrar bajas y administrar equipos.",
                "Instalación completa con rol Administrador explícito.", "Edición de la configuración técnica desde la interfaz.", "15-1244.00"));
    }

    private static ProfessionalPosition Position(int id, string area, string title, string function,
        string? role, string operations, string scope, string? pending, string occupationCode) => new()
    {
        Id = id, Area = area, Title = title, Function = function, ExpectedRole = role,
        Operations = operations, Scope = scope, Pending = pending, OccupationCode = occupationCode
    };
}

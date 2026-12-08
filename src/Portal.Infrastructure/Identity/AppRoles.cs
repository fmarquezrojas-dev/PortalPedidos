using System;
using System.Collections.Generic;

namespace Portal.Infrastructure.Identity;

public static class AppRoles
{
    // Identity utiliza estos nombres para las asignaciones de usuarios y las políticas.
    public const string Seller = "Vendedor";

    public const string Operator = "Operador";

    public const string Admin = "Administrador";

    public const string SalesSupervisor = "SupervisorComercial";

    public const string CommercialManagement = "GerenciaComercial";

    public const string Auditor = "Auditor";

    public const string AssignedOrderReader = "ConsultaPedidosPropios";
    public const string OperationsReader = "SeguimientoOperativo";
    public const string IntegrationReader = "DiagnosticoERP";

    public const string RecoveryOperator = "RecuperacionERP";
    public const string RecoveryRoles = Admin + "," + Operator + "," + RecoveryOperator;
    public const string AuditRoles = Admin + "," + Operator + "," + Auditor;

    // Catálogo de roles reconocidos por PortalPedidos.
    public static IReadOnlyList<string> All { get; } =
        Array.AsReadOnly(new[]
        {
            Admin,
            Seller,
            SalesSupervisor,
            Operator,
            CommercialManagement,
            Auditor,
            AssignedOrderReader,
            OperationsReader,
            IntegrationReader,
            RecoveryOperator
        });
}

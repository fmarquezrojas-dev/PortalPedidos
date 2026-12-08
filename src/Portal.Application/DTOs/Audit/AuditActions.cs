using System.Collections.Generic;

namespace Portal.Application.DTOs.Audit;

// El resultado describe la operación registrada en ese momento.
public static class AuditActions
{
    public static IReadOnlyDictionary<string, (string Label, string Result)> Known { get; } =
        new Dictionary<string, (string, string)>
        {
            ["Order.DraftCreated"] = ("Borrador creado", "Completed"),
            ["Order.DraftUpdated"] = ("Borrador actualizado", "Completed"),
            ["Order.DraftCancelled"] = ("Borrador cancelado", "Completed"),
            ["Order.SubmissionQueued"] = ("Pedido enviado a integración", "Pending"),
            ["Order.CopiedFromRejected"] = ("Copia de pedido rechazado creada", "Completed"),
            ["Order.ErpConfirmed"] = ("Pedido confirmado por el ERP", "Completed"),
            ["Order.ErpRejected"] = ("Pedido rechazado por el ERP", "Error"),
            ["Integration.LookupNotFound"] = ("Resultado aún no encontrado en el ERP", "Pending"),
            ["Integration.RecoveryRequested"] = ("Recuperación de integración solicitada", "Pending"),
            ["Integration.Failed"] = ("Fallo de comunicación registrado", "Error"),
            ["Integration.Stopped"] = ("Procesamiento automático detenido", "Error"),
            ["CustomerPortfolio.Assigned"] = ("Responsable comercial asignado", "Completed"),
            ["CustomerPortfolio.Reassigned"] = ("Responsable comercial cambiado", "Completed"),
            ["CustomerPortfolio.Released"] = ("Asignación comercial retirada", "Completed"),
            ["SalesTeam.Created"] = ("Equipo comercial creado", "Completed"),
            ["SalesTeam.MemberAdded"] = ("Vendedor incorporado al equipo", "Completed"),
            ["SalesTeam.MemberRemoved"] = ("Vendedor retirado del equipo", "Completed"),
            ["User.Created"] = ("Cuenta de usuario creada", "Completed"),
            ["User.AccessUpdated"] = ("Accesos del usuario actualizados", "Completed"),
            ["User.PositionUpdated"] = ("Cargo profesional actualizado", "Completed"),
            ["User.PositionEnded"] = ("Asignación de cargo finalizada", "Completed"),
            ["User.EmploymentTerminated"] = ("Cese registrado", "Completed"),
            ["CustomerPortfolio.CoverageGranted"] = ("Suplencia comercial concedida", "Completed"),
            ["CustomerPortfolio.CoverageRevoked"] = ("Suplencia comercial revocada", "Completed"),
        };

    public static string Result(string action) =>
        Known.TryGetValue(action, out var entry) ? entry.Result : "Recorded";
}

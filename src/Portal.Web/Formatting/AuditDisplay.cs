using System.Linq;
using Portal.Application.DTOs.Audit;
namespace Portal.Web.Formatting;

public static class AuditDisplay
{
    public static string Action(string code) =>
        AuditActions.Known.TryGetValue(code, out var entry) ? entry.Label : code;

    public static readonly (string Code, string Label)[] Modules =
    {
        ("Order", "Pedidos"), ("Integration", "Integraciones"), ("CustomerPortfolio", "Cartera"),
        ("SalesTeam", "Equipos"), ("User", "Usuarios")
    };

    public static string Module(string action)
    {
        string code = action.Split('.')[0];
        return Modules.FirstOrDefault(item => item.Code == code).Label ?? code;
    }

    public static (string Label, string Tone, string Icon) Appearance(string action) =>
        AuditActions.Result(action) switch
        {
            "Error" => ("Error", "red", "unplug"),
            "Pending" => ("Pendiente", "orange", "refresh-cw"),
            "Completed" => ("Correcto", "teal", action == "Order.ErpConfirmed" ? "package-check" : "list-checks"),
            _ => ("Registrado", "gray", "activity")
        };
    public static string Actor(string type) => type switch
    {
        "System" => "Proceso automático", "User" => "Usuario", _ => type
    };
    public static string Entity(string type) => type switch
    {
        "SalesOrder" => "Pedido", "OutboxMessage" => "Integración", "ApplicationUser" => "Cuenta de usuario",
        "Customer" => "Cliente", "CustomerAssignment" => "Asignación comercial",
        "SalesTeam" => "Equipo comercial", "SalesTeamMember" => "Miembro de equipo", _ => type
    };
}

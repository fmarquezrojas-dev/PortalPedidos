namespace Portal.Application.Interfaces.Orders;

// Solo se emiten comprobantes de clientes elegibles y productos activos.
public sealed record CommercialSelection(Guid Id, string Code, string Name, long Version,
    string? Unit = null, decimal? Price = null, bool RequiresAcceptance = false);

public interface ISelectionProof
{
    string Issue(CommercialSelection selection);
    CommercialSelection? Read(string? proof, Guid expectedId);
}

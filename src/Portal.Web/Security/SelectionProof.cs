using System.Security.Cryptography;
using System.Text.Json;
using Microsoft.AspNetCore.DataProtection;
using Portal.Application.Interfaces.Orders;
using Portal.Application.Interfaces.Security;

namespace Portal.Web.Security;

public sealed class SelectionProof(IDataProtectionProvider provider, ICurrentUser actor) : ISelectionProof
{
    private ITimeLimitedDataProtector Protector => provider
        .CreateProtector("PortalPedidos.CommercialSelection.v1", actor.UserId ?? throw new UnauthorizedAccessException())
        .ToTimeLimitedDataProtector();

    public string Issue(CommercialSelection selection) =>
        Protector.Protect(JsonSerializer.Serialize(selection), TimeSpan.FromHours(2));

    public CommercialSelection? Read(string? proof, Guid expectedId)
    {
        if (string.IsNullOrEmpty(proof) || proof.Length > 4096) return null;
        try
        {
            var selection = JsonSerializer.Deserialize<CommercialSelection>(Protector.Unprotect(proof));
            return selection?.Id == expectedId ? selection : null;
        }
        catch (Exception ex) when (ex is CryptographicException or FormatException or JsonException)
        {
            return null;
        }
    }
}

using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Portal.Domain.Entities;

namespace Portal.Infrastructure.Integration;

public static class OrderPayload
{
    public static (string Json, string Hash) Encode(SalesOrder order, IEnumerable<SalesOrderLine> lines)
    {
        // Normalizar la escala decimal para construir el mensaje.
        static decimal FixedDecimal(decimal value, string format)
        {
            return decimal.Parse(
                value.ToString(format, CultureInfo.InvariantCulture),
                CultureInfo.InvariantCulture);
        }

        var payload = new
        {
            schemaVersion = 1,
            externalReference = order.Id.ToString("D"),
            customerCode = order.CustomerCode,
            requestedDate = order.RequestedDate.ToString(
                "yyyy-MM-dd",
                CultureInfo.InvariantCulture),
            currency = order.Currency,
            warehouseCode = "01",
            subtotal = FixedDecimal(order.Subtotal, "0.00"),
            lines = lines.Select(line => new
            {
                lineNumber = line.LineNumber,
                itemCode = line.ItemCode,
                quantity = (int)line.Quantity,
                unitPrice = FixedDecimal(line.UnitPrice, "0.0000"),
                lineAmount = FixedDecimal(line.LineAmount, "0.00")
            }).ToArray()
        };

        string payloadJson = JsonSerializer.Serialize(payload);

        string payloadHash = Convert.ToHexString(
            SHA256.HashData(Encoding.UTF8.GetBytes(payloadJson)))
            .ToLowerInvariant();
        return (payloadJson, payloadHash);
    }
}

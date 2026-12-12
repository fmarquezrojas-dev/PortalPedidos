using System.Text.Json;
using Portal.Application.DTOs.Erp;
using Portal.Application.Exceptions;
using Portal.Infrastructure.Synchronization;

var customer = new ErpCustomerDto { Code = "C", Name = "Cliente" };
var item = new ErpItemDto { Code = "P", Name = "Producto", UnitCode = "UND", UnitPrice = 10 };
var stock = new ErpStockDto { ItemCode = "P", WarehouseCode = "01", Available = 10 };

ErpCatalogSnapshotDto Snapshot(object? customers, object? items, object? stocks)
{
    // Simula también valores nulos que el JSON admite pese al contrato del DTO.
    var json = JsonSerializer.Serialize(new {
        CatalogVersion = 1, ObservedAtUtc = DateTime.UtcNow, Currency = "PEN", WarehouseCode = "01",
        Customers = customers, Items = items, Stocks = stocks
    });
    return JsonSerializer.Deserialize<ErpCatalogSnapshotDto>(json)
        ?? throw new InvalidOperationException("Falta el catálogo de prueba");
}

var customers = new[] { customer };
var items = new[] { item };
var stocks = new[] { stock };
ErpCatalogValidator.Validate(Snapshot(customers, items, stocks));
// Un código repetido también sería inválido y ocultaría una regresión del límite.
var uniqueCustomers = Enumerable.Range(1, 10001)
    .Select(i => new ErpCustomerDto { Code = $"C{i}", Name = "Cliente" }).ToArray();
ErpCatalogValidator.Validate(Snapshot(uniqueCustomers.Take(10000), items, stocks));
var invalid = new[] {
    Snapshot(null, items, stocks),
    Snapshot(customers, null, stocks),
    Snapshot(customers, items, null),
    Snapshot(new object?[1], items, stocks),
    Snapshot(customers, new object?[1], stocks),
    Snapshot(customers, items, new object?[1]),
    Snapshot(customers, items, Array.Empty<object>()),
    Snapshot(new[] { customer, customer }, items, stocks),
    Snapshot(customers, items, new[] { new ErpStockDto { ItemCode = "X", WarehouseCode = "01" } }),
    Snapshot(uniqueCustomers, items, stocks)
};
foreach (var snapshot in invalid)
{
    try
    {
        ErpCatalogValidator.Validate(snapshot);
        throw new InvalidOperationException("Se aceptó un catálogo inválido.");
    }
    catch (ErpClientException exception) when (exception.Code == "CATALOG_INVALID")
    {
        // Solo este error representa el rechazo previsto.
    }
}
Console.WriteLine($"Catálogos: 2 válidos (incluido el límite de 10.000), {invalid.Length} rechazados con CATALOG_INVALID.");

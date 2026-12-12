using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Portal.Application.DTOs.Catalog;
using Portal.Application.Interfaces.Catalog;
using Portal.Infrastructure.Persistence;
using Portal.Infrastructure.Queries.Common;

namespace Portal.Infrastructure.Queries.Catalog;

public sealed class ProductCatalogQuery : IProductCatalogQuery
{
    private readonly PortalDbContext _dbContext;

    public ProductCatalogQuery(PortalDbContext dbContext)
    {
        _dbContext = dbContext;
    }

    public async Task<ProductCatalogPageDto> SearchAsync(
        string? search,
        int pageNumber,
        int pageSize,
        CancellationToken cancellationToken = default,
        CatalogAvailability? availability = null)
    {
        string normalizedSearch = search?.Trim() ?? string.Empty;

        if (normalizedSearch.Length > 100)
        {
            throw new ArgumentException(
                "La búsqueda no puede superar los 100 caracteres.",
                nameof(search));
        }

        pageSize = Math.Clamp(pageSize, 1, 100);

        var productsQuery = _dbContext.Products
            .AsNoTracking()
            .Where(product => product.IsActive);

        if (!string.IsNullOrWhiteSpace(normalizedSearch))
        {
            productsQuery = productsQuery.Matching(normalizedSearch);
        }

        var itemsQuery =
            from product in productsQuery
            join stock in _dbContext.InventorySnapshots
                .AsNoTracking()
                .Where(stock => stock.WarehouseCode == "01")
                on product.Id equals stock.ProductId into stockGroup
            from stock in stockGroup.DefaultIfEmpty()
            from reading in _dbContext.CatalogSyncStates.AsNoTracking().Where(s => s.Id == 1).DefaultIfEmpty()
            select new ProductCatalogItemDto
            {
                Id = product.Id,
                Code = product.ExternalCode,
                Name = product.Name,
                UnitCode = product.UnitCode,
                UnitPrice = product.UnitPrice,
                AvailableStock = stock == null
                    ? (decimal?)null
                    : stock.Available,
                StockObservedAtUtc = stock == null
                    ? (DateTime?)null
                    : reading != null && reading.CurrentVersion == stock.CatalogVersion &&
                        stock.ObservedAtUtc == reading.InventoryAnchorUtc && reading.LastObservedAtUtc >= stock.ObservedAtUtc
                        ? reading.LastObservedAtUtc : stock.ObservedAtUtc
            };

        var counts = await itemsQuery.GroupBy(item => 1).Select(group => new
        {
            Total = group.Count(),
            Available = group.Count(item => item.AvailableStock > 0),
            OutOfStock = group.Count(item => item.AvailableStock == 0),
            NoReading = group.Count(item => item.AvailableStock == null)
        }).SingleOrDefaultAsync(cancellationToken);
        var filtered = availability switch
        {
            CatalogAvailability.Available => itemsQuery.Where(item => item.AvailableStock > 0),
            CatalogAvailability.OutOfStock => itemsQuery.Where(item => item.AvailableStock == 0),
            CatalogAvailability.NoReading => itemsQuery.Where(item => item.AvailableStock == null),
            _ => itemsQuery
        };
        int totalCount = (availability switch
        {
            CatalogAvailability.Available => counts?.Available,
            CatalogAvailability.OutOfStock => counts?.OutOfStock,
            CatalogAvailability.NoReading => counts?.NoReading,
            _ => counts?.Total
        }) ?? 0;
        int totalPages = Math.Max(1, (int)Math.Ceiling(totalCount / (double)pageSize));
        pageNumber = Math.Clamp(pageNumber, 1, totalPages);
        var items = await filtered.OrderBy(item => item.Name).ThenBy(item => item.Id)
            .Skip((pageNumber - 1) * pageSize)
            .Take(pageSize)
            .ToListAsync(cancellationToken);

        var syncState = await _dbContext.CatalogSyncStates
            .AsNoTracking()
            .SingleOrDefaultAsync(
                state => state.Id == 1,
                cancellationToken);

        var current = syncState?.CurrentVersion;
        var anchor = syncState?.InventoryAnchorUtc;
        var observed = syncState?.LastObservedAtUtc;
        DateTime? catalogObservedAtUtc = await _dbContext
            .InventorySnapshots
            .AsNoTracking()
            .Where(stock => stock.WarehouseCode == "01")
            .Select(stock => stock.CatalogVersion == current && stock.ObservedAtUtc == anchor && observed >= stock.ObservedAtUtc
                ? observed : (DateTime?)stock.ObservedAtUtc)
            .MinAsync(cancellationToken);

        return new ProductCatalogPageDto
        {
            Search = normalizedSearch,
            Items = items,
            TotalCount = totalCount,
            MatchingCount = counts?.Total ?? 0,
            Availability = availability,
            AvailableCount = counts?.Available ?? 0,
            OutOfStockCount = counts?.OutOfStock ?? 0,
            PageNumber = pageNumber,
            PageSize = pageSize,
            CatalogVersion = syncState?.CurrentVersion ?? 0,
            LastSuccessAtUtc = syncState?.LastSuccessAtUtc,
            CatalogObservedAtUtc = catalogObservedAtUtc,
            LastErrorCode = syncState?.LastErrorCode
        };
    }
}

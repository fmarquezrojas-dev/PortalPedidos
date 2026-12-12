namespace Portal.Domain.Entities;

/// <summary>Una lectura permite ofrecer enteros. La reserva solo la hace el ERP.</summary>
public sealed record StockReading(string Status, decimal? Available, DateTime? ObservedAtUtc,
    int RemainingSeconds, bool ConnectionProblem)
{
    public bool Covers(decimal quantity) => Status == "fresh" && Available >= quantity;

    public static StockReading Evaluate(CatalogSyncState? state, InventorySnapshot? stock, long productVersion, DateTime nowUtc)
    {
        bool offline = state?.LastErrorCode is "ERP_CONNECTION_FAILED" or "ERP_TIMEOUT" or "ERP_UNAVAILABLE";
        if (stock is null || stock.WarehouseCode != "01")
            return new("missing", null, null, 0, offline);

        var observed = DateTime.SpecifyKind(state?.EffectiveObservation(stock) ?? stock.ObservedAtUtc, DateTimeKind.Utc);
        if (state is null || !state.IsFreshForSubmission(nowUtc) ||
            stock.CatalogVersion != state.CurrentVersion || productVersion != state.CurrentVersion ||
            observed < nowUtc.AddMinutes(-5) || observed > nowUtc.AddMinutes(1) || stock.Available < 0)
            return new("stale", null, observed, 0, offline);

        var last = state.LastSuccessAtUtc!.Value;
        var earlier = observed < last ? observed : last;
        return new("fresh", decimal.Floor(stock.Available), observed,
            (int)Math.Floor((earlier.AddMinutes(5) - nowUtc).TotalSeconds), offline);
    }
}

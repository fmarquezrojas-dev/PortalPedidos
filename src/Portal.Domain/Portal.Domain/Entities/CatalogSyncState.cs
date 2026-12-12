using System;

namespace Portal.Domain.Entities;

public class CatalogSyncState
{
    public int Id { get; set; } = 1;

    public DateTime? LastSuccessAtUtc { get; set; }

    // Hora del origen de la última foto completa y marca común de sus filas físicas.
    public DateTime? LastObservedAtUtc { get; set; }
    public DateTime? InventoryAnchorUtc { get; set; }

    public long CurrentVersion { get; set; }

    public string? LastErrorCode { get; set; }

    public byte[] RowVersion { get; set; } = Array.Empty<byte>();

    public bool IsFreshForSubmission(DateTime nowUtc) =>
        CurrentVersion > 0 &&
        LastSuccessAtUtc >= nowUtc.AddMinutes(-5) &&
        LastSuccessAtUtc <= nowUtc.AddMinutes(1) &&
        (LastObservedAtUtc is null ||
            (LastObservedAtUtc >= nowUtc.AddMinutes(-5) && LastObservedAtUtc <= nowUtc.AddMinutes(1)));

    public DateTime EffectiveObservation(InventorySnapshot stock) =>
        stock.CatalogVersion == CurrentVersion && stock.ObservedAtUtc == InventoryAnchorUtc &&
        LastObservedAtUtc is DateTime latest && latest >= stock.ObservedAtUtc ? latest : stock.ObservedAtUtc;
}

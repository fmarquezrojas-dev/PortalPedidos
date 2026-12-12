using System.Diagnostics;
using System.Diagnostics.Metrics;
using Microsoft.Extensions.Caching.Memory;

namespace Portal.Web.Models.Orders;

// Ventana local acotada. Solo se exportan conteos y duraciones, sin etiquetas por pedido o persona.
internal static class OrderPilot
{
    private static readonly Meter Meter = new("PortalPedidos.Orders");
    private static readonly Counter<long> Drafts = Meter.CreateCounter<long>("drafts.attempted");
    private static readonly Counter<long> First = Meter.CreateCounter<long>("drafts.first_save");
    private static readonly Counter<long> Sends = Meter.CreateCounter<long>("submissions.attempted");
    private static readonly Counter<long> Shortages = Meter.CreateCounter<long>("submissions.shortage");
    private static readonly Histogram<double> Correction = Meter.CreateHistogram<double>("orders.correction", "s");
    private static readonly MemoryCache Attempts = new(new MemoryCacheOptions { SizeLimit = 20000 });
    private static readonly object Gate = new();

    public static bool Begin(Guid id)
    {
        lock (Gate)
        {
            if (Attempts.TryGetValue(id, out _)) return false;
            Remember(id, true);
            Drafts.Add(1);
            return true;
        }
    }

    public static void Submission() => Sends.Add(1);

    public static void Blocked(Guid id, bool shortage)
    {
        if (shortage) Shortages.Add(1);
        lock (Gate)
        {
            if (!Attempts.TryGetValue((id, shortage), out _))
                Remember((id, shortage), Stopwatch.GetTimestamp());
        }
    }

    public static void Success(Guid id, bool first = false, bool submission = false)
    {
        if (first) First.Add(1);
        lock (Gate)
        {
            if (!Attempts.TryGetValue((id, submission), out long start)) return;
            Attempts.Remove((id, submission));
            Correction.Record(Stopwatch.GetElapsedTime(start).TotalSeconds,
                new KeyValuePair<string, object?>("stage", submission ? "submit" : "save"));
        }
    }

    private static void Remember(object key, object value) =>
        Attempts.Set(key, value, new MemoryCacheEntryOptions().SetSize(1).SetAbsoluteExpiration(TimeSpan.FromHours(2)));
}

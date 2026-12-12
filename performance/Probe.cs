// Se compila solo en la copia de rendimiento. Nunca registra SQL, parámetros ni URL.
using System.Diagnostics;
using System.Text.Json;
using Microsoft.EntityFrameworkCore.Diagnostics;

public sealed class PerfProbe : IObserver<DiagnosticListener>, IObserver<KeyValuePair<string, object?>>
{
    private static readonly AsyncLocal<Measurement?> Current = new();
    private static readonly HashSet<string> Events = [
        RelationalEventId.CommandExecuted.Name!,
        RelationalEventId.TransactionStarted.Name!,
        RelationalEventId.TransactionCommitted.Name!,
        CoreEventId.StartedTracking.Name!,
        CoreEventId.SaveChangesCompleted.Name!
    ];

    public static void Start()
    {
        DiagnosticListener.AllListeners.Subscribe(new PerfProbe());
        ActivitySource.AddActivityListener(new ActivityListener
        {
            ShouldListenTo = source => source.Name == "System.Net.Http",
            Sample = (ref ActivityCreationOptions<ActivityContext> _) => ActivitySamplingResult.AllData,
            ActivityStopped = activity =>
            {
                if (activity.OperationName == "System.Net.Http.HttpRequestOut")
                    Write(new { op = "erp_" + activity.GetTagItem("http.request.method"),
                        ms = activity.Duration.TotalMilliseconds });
            }
        });
    }

    public static IDisposable Measure(string operation)
    {
        var measurement = new Measurement(operation);
        Current.Value = measurement;
        return measurement;
    }

    private static void Write(object value) =>
        Console.WriteLine("PP_PERF " + JsonSerializer.Serialize(value));

    private sealed class Measurement(string operation) : IDisposable
    {
        public readonly Stopwatch Timer = Stopwatch.StartNew();
        public int Commands, Tracked, Saved;
        public double SqlMs, TxMs, TxStart;
        public void Dispose()
        {
            Current.Value = null;
            Write(new { op = operation, ms = Timer.Elapsed.TotalMilliseconds,
                Commands, Tracked, Saved, SqlMs, TxMs });
        }
    }

    public void OnNext(DiagnosticListener listener)
    {
        if (listener.Name == "Microsoft.EntityFrameworkCore")
            listener.Subscribe(this, Events.Contains);
    }

    public void OnNext(KeyValuePair<string, object?> entry)
    {
        var sample = Current.Value;
        if (sample == null) return;
        if (entry.Value is CommandExecutedEventData cmd)
        {
            sample.Commands++;
            sample.SqlMs += cmd.Duration.TotalMilliseconds;
        }
        else if (entry.Key == RelationalEventId.TransactionStarted.Name)
            sample.TxStart = sample.Timer.Elapsed.TotalMilliseconds;
        else if (entry.Key == RelationalEventId.TransactionCommitted.Name)
            sample.TxMs += sample.Timer.Elapsed.TotalMilliseconds - sample.TxStart;
        else if (entry.Key == CoreEventId.StartedTracking.Name)
            sample.Tracked++;
        else if (entry.Value is SaveChangesCompletedEventData saved)
            sample.Saved += saved.EntitiesSavedCount;
    }

    public void OnError(Exception error) { }
    public void OnCompleted() { }
}

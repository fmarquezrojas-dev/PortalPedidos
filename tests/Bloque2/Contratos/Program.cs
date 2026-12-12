using System.Net;
using Portal.Domain.Entities;
using System.Text;
using Portal.Infrastructure.Integrations.Erp;
using Portal.Application.Exceptions;

const int cap = 4194304;
string json = """{"catalogVersion":2,"observedAtUtc":"2026-12-12T00:00:00Z","currency":"PEN","warehouseCode":"01","customers":[],"items":[],"stocks":[]}""";
static HttpClient Client(Func<Stream> stream, long? advertised, int limit = cap)
{
    return new HttpClient(new Handler(stream, advertised))
    {
        BaseAddress = new Uri("https://localhost/"),
        Timeout = TimeSpan.FromSeconds(3),
        MaxResponseContentBufferSize = limit
    };
}
Func<Stream> Body(int length) => () => new BodyStream(Encoding.UTF8.GetBytes(json.PadRight(length)));
using (var legacy = Client(Body(2468511), null, 2097152))
{
    try { await legacy.GetAsync("/"); throw new Exception("No se aplicó el límite anterior"); }
    catch (HttpRequestException error) when (error.HttpRequestError == HttpRequestError.ConfigurationLimitExceeded)
    { Console.WriteLine($"2 MiB / 2468511: {error.HttpRequestError}"); }
}
async Task Check(string label, string expected, Func<Stream> stream, long? declared=null, bool cancel=false)
{
    using var source = new CancellationTokenSource();
    using var client = Client(stream,declared);
    if (cancel) source.CancelAfter(80);
    if (expected=="ERP_TIMEOUT") client.Timeout=TimeSpan.FromMilliseconds(150);
    string actual;
    try
    {
        await new ErpSimulatorClient(client).GetCatalogAsync(source.Token);
        actual="ok";
    }
    catch (ErpClientException ex) { actual=ex.Code; }
    catch (OperationCanceledException) when (source.IsCancellationRequested) { actual="cancel"; }
    if (actual!=expected) throw new Exception($"{label} {actual} en lugar de {expected}");
    Console.WriteLine($"{label} {actual}");
}
await Check("exacto", "ok",Body(cap),cap);
await Check("sin cabecera","ok",Body(cap));
await Check("exceso", "ERP_CATALOG_TOO_LARGE", Body(cap+1));
await Check("declarado", "ERP_CATALOG_TOO_LARGE", Body(cap+1), cap+1);
await Check("mayor que cabecera", "ERP_CATALOG_TOO_LARGE", Body(cap+1), 100);
await Check("incompleto","ERP_TRUNCATED_RESPONSE",Body(200),201);
await Check("inválido","ERP_INVALID_RESPONSE",()=>new BodyStream("{"u8.ToArray()));
await Check("caída","ERP_CONNECTION_FAILED",()=>throw new HttpRequestException());
await Check("espera","ERP_TIMEOUT",()=>new BodyStream([],true));
await Check("cancelación","cancel",()=>new BodyStream([],true),cancel:true);

var instant = new DateTime(2026, 12, 12, 12, 0, 0, DateTimeKind.Utc);
var state = new CatalogSyncState { CurrentVersion=2, InventoryAnchorUtc=instant };
var item = new InventorySnapshot { CatalogVersion=2, WarehouseCode="01", ObservedAtUtc=instant, Available=3.99m };
StockReading At(DateTime now) => StockReading.Evaluate(state,item,2,now);
for (int minute=0; minute<=6; minute++)
{
    state.LastObservedAtUtc = state.LastSuccessAtUtc = instant.AddMinutes(minute);
    if (!At(instant.AddMinutes(minute)).Covers(3) || At(instant.AddMinutes(minute)).Covers(4))
        throw new Exception("No se respetó la lectura válida.");
}
var lastRead = instant.AddMinutes(6);
if (!At(lastRead.AddMinutes(5)).Covers(3) || At(lastRead.AddMinutes(5).AddTicks(1)).Covers(3) ||
    !At(lastRead.AddMinutes(-1)).Covers(3) || At(lastRead.AddMinutes(-1).AddTicks(-1)).Covers(3))
    throw new Exception("Límites de reloj global");
item.ObservedAtUtc = instant.AddTicks(-1);
if (At(lastRead).Covers(1)) throw new Exception("No se puede extender una lectura ajena");
state.InventoryAnchorUtc = null;
foreach (var seconds in new[] { -301, -300, 60, 61 })
{
    item.ObservedAtUtc = lastRead.AddSeconds(seconds);
    if (At(lastRead).Covers(1) != (seconds is -300 or 60)) throw new Exception("Límite del artículo");
}
item.ObservedAtUtc = lastRead;
item.CatalogVersion--;
if (At(lastRead).Covers(1)) throw new Exception("Versión");
if (StockReading.Evaluate(state,null,2,lastRead).Status != "missing") throw new Exception("Ausente");
Console.WriteLine("Vigencia: seis minutos, fracción, vencimiento, futuro, límites, versión, ausencia y cobertura correctos.");

sealed class Handler(Func<Stream> stream,long? advertised) : HttpMessageHandler
{
    protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
    {
        var content = new StreamContent(stream());
        content.Headers.ContentLength=advertised;
        return Task.FromResult(new HttpResponseMessage(HttpStatusCode.OK) { Content=content });
    }
}
sealed class BodyStream(byte[] data, bool stall=false) : MemoryStream(data)
{
    public override bool CanSeek=>false;
    public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken cancellationToken=default)
    {
        if (stall) await Task.Delay(Timeout.Infinite,cancellationToken);
        return await base.ReadAsync(buffer,cancellationToken);
    }
}

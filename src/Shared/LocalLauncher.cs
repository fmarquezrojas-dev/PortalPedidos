using Microsoft.Extensions.Hosting;

namespace PortalPedidos.Hosting;

internal static class LocalLauncher
{
    public static void ObserveInput(IHostApplicationLifetime lifetime)
    {
        if (Environment.GetEnvironmentVariable("PORTAL_LOCAL_LAUNCHER") != "1" || !Console.IsInputRedirected)
            return;

        // El iniciador mantiene abierto el extremo de escritura durante toda su sesión.
        _ = Task.Run(() =>
        {
            using var input = Console.OpenStandardInput();
            try { input.ReadByte(); }
            catch (IOException) { /* La consola del iniciador ya se cerró. */ }
            lifetime.StopApplication();
        });
    }
}

using Portal.Application.Exceptions;

namespace Portal.Infrastructure.Integrations.Erp;

// El propietario del flujo es HttpResponseMessage. El deserializador solo lee en modo asíncrono.
internal sealed class CatalogReadStream(Stream source, long limit, long? declared) : Stream
{
    public long BytesRead { get; private set; }

    public static ErpClientException TooLarge(long limit, long observed) =>
        new("ERP_CATALOG_TOO_LARGE", $"El catálogo supera el límite de {limit} bytes. " +
            $"Tamaño declarado o leído de al menos {observed} bytes.");

    public static ErpClientException Truncated() =>
        new("ERP_TRUNCATED_RESPONSE", "Se interrumpió la recepción del catálogo antes de completarse.");

    public override async ValueTask<int> ReadAsync(Memory<byte> buffer, CancellationToken cancellationToken = default)
    {
        if (buffer.IsEmpty) return 0;
        // Un byte adicional diferencia el fin exacto de un cuerpo que supera el presupuesto.
        int count = await source.ReadAsync(buffer[..(int)Math.Min(buffer.Length, limit - BytesRead + 1)], cancellationToken);
        BytesRead += count;
        if (BytesRead > limit) throw TooLarge(limit, BytesRead);
        if (count == 0 && declared.HasValue && BytesRead != declared.Value) throw Truncated();
        return count;
    }

    public override bool CanRead => true;
    public override bool CanWrite => false;
    public override bool CanSeek => false;
    public override long Length => throw new NotSupportedException();
    public override long Position { get => throw new NotSupportedException(); set => throw new NotSupportedException(); }
    public override int Read(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    public override long Seek(long offset, SeekOrigin origin) => throw new NotSupportedException();
    public override void SetLength(long value) => throw new NotSupportedException();
    public override void Write(byte[] buffer, int offset, int count) => throw new NotSupportedException();
    public override void Flush() => throw new NotSupportedException();
}

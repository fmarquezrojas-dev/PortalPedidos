using Portal.Domain.Enums;

namespace Portal.Application.DTOs.Dashboard;

public sealed record CompanyResult(OrderStatus Status, string Currency, int Count, decimal Subtotal);

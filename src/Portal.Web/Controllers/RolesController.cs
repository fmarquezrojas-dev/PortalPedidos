using System;
using System.Threading;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Portal.Application.Interfaces.Security;
using Portal.Web.Security;

namespace Portal.Web.Controllers;

[Authorize(Policy = AppPolicies.ViewRoles)]
[ResponseCache(
    NoStore = true,
    Location = ResponseCacheLocation.None)]
public sealed class RolesController : Controller
{
    private readonly IRoleDirectoryQuery _query;

    public RolesController(
        IRoleDirectoryQuery query)
    {
        _query = query;
    }

    [HttpGet]
    public async Task<IActionResult> Positions(CancellationToken cancellationToken) =>
        View(await _query.GetPositionsAsync(cancellationToken));

    [HttpGet]
    public async Task<IActionResult> Index(
        string? search,
        CancellationToken cancellationToken = default)
    {
        try
        {
            var model = await _query.GetAsync(
                cancellationToken);
            search = search?.Trim();
            if (search?.Length > 100) return BadRequest("La búsqueda no puede superar 100 caracteres.");
            if (!string.IsNullOrEmpty(search))
                model = model.Where(role => role.Name.Contains(search, StringComparison.OrdinalIgnoreCase)
                    || role.DisplayName.Contains(search, StringComparison.OrdinalIgnoreCase)
                    || role.Description.Contains(search, StringComparison.OrdinalIgnoreCase)).ToArray();
            ViewData["Search"] = search;
            return View(model);
        }
        catch (UnauthorizedAccessException)
        {
            return Forbid();
        }
    }
}

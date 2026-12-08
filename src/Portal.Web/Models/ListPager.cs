namespace Portal.Web.Models;

public record ListPager(int Page, int Pages, int Total, int? PageSize,
    Dictionary<string, string> Query, string PageKey = "pageNumber");

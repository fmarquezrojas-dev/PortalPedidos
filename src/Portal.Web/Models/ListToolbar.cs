namespace Portal.Web.Models;

public record ListToolbar(string Title, int Count, string Placeholder, Dictionary<string, string> Query,
    bool HasFilters = true, string SearchKey = "search", bool Numeric = false)
{
    public int FilterCount => Query.Count(pair => pair.Key != SearchKey && pair.Key is not ("result" or "pageSize") && pair.Value != "");
}

---
name: silk-profiler
description: Silk Profiler MCP workflow for diagnosing and optimizing Django endpoints. Use when investigating slow requests, finding N+1 queries, explaining slow queries, or profiling Python code with @silk_profile.
---

# Silk Profiler MCP

An MCP server exposing django-silk profiling data as tools for any MCP-compatible AI
assistant. Enables query-level investigation and optimization directly from the conversation.

## Setup

The server runs automatically via `.mcp.json` when your AI assistant starts. It requires:
- The Django dev server to be running with Silk middleware active
- The dev server to have received requests (Silk only has data after endpoints are hit)

See the [django-silk-mcp README](https://github.com/vintasoftware/django-silk-mcp) for
`.mcp.json` configuration examples.

## Workflow

1. Hit the endpoint you want to optimize (browser, curl, DRF browsable API, etc.)
2. Ask: *"look at GET /api/your-endpoint/ and make it faster"*
3. The assistant uses the tools below to diagnose
4. The assistant produces a **summary table** of all findings and proposes an implementation strategy (see below)

## Request confirmation before analysis

When beginning an investigation, always use a discovery tool (`get_slow_requests`, `get_most_expensive_endpoints`, or `compare_requests`) first to identify candidate requests. Once a matching request is found:

1. **Show the matched request to the user** — display path, method, timing, query count, and `request_id`.
2. **Ask the user to confirm** — explicitly ask: *"Is this the request you want to investigate? (request_id: `<id>`)"*
3. **Wait for confirmation** before running any drill-down tools.
4. **Use the confirmed `request_id`** for all subsequent analysis (`get_request_time_breakdown`, `get_duplicate_queries`, `get_query_sources`, `explain_slow_queries`, etc.) — never rely on `request_path` fallback after the request is confirmed.

## Tools

| Tool | What it does | When to use |
|---|---|---|
| `get_most_expensive_endpoints` | Ranks all endpoints by avg DB time | Start here — find what to optimize |
| `get_request_time_breakdown` | DB% vs Python% for a path | Confirm DB is actually the bottleneck |
| `get_duplicate_queries` | Detects N+1 patterns | First optimization to check |
| `get_query_sources` | Shows which project code line triggered each query | Pinpoints exactly where to add `select_related` |
| `get_overfetched_fields` | Compares SQL columns vs serializer fields | Find candidates for `.only()` |
| `explain_slow_queries` | Runs `EXPLAIN ANALYZE` on slow queries | Reveals missing indexes and sequential scans |
| `get_request_queries` | All SQL for the latest request to a path | Full picture of what a request does |
| `get_slow_queries` | Slowest individual queries across all requests | Global worst offenders |
| `get_slow_requests` | Slowest HTTP requests overall | Global worst offenders |
| `compare_requests` | Shows last N requests with timing | Validate that an optimization worked |
| `get_cprofile_hotspots` | cProfile function-level timings for a request | Identify Python hotspots without decorators |
| `get_python_profiles` | `@silk_profile` block timings with DB/Python breakdown | Deep-dive into annotated functions |

## Full diagnosis scope — DB and Python

Always investigate **both sides** before proposing fixes:

**DB side** (use silk tools):
- N+1 queries (`get_duplicate_queries`, `get_query_sources`)
- Missing indexes / sequential scans (`explain_slow_queries`)
- Over-fetched columns (`get_overfetched_fields`)
- Repeated identical queries (singleton hits called per object)

**Python side** (read serializers, models, helpers):
- `SerializerMethodField` methods repeating the same DB call per object or per field
- Helper functions called multiple times per request with the same inputs
- Prefetched data bypassed by `.filter()` / `.exclude()` inside a method (use `.all()` + Python filtering instead)
- `to_representation` opportunities to compute something once and share it across multiple `get_*` methods via `self.context`
- Use `get_cprofile_hotspots` to identify which functions consume the most CPU time — no decorators needed, always available
- If the endpoint is heavily Python-bound (>60% Python time) and cProfile hotspots point to a specific function worth deeper inspection, suggest adding `@silk_profile` — see the Python profiling section below

## Summary table and implementation strategy

After completing diagnosis, **always produce a summary table** of all findings before writing any code:

```
| Fix | What it changes | DB savings | Python savings | Estimated impact |
|-----|----------------|------------|----------------|-----------------|
| ... | ...            | ...        | ...            | High/Med/Low    |
```

- Sort rows by estimated impact (highest first).
- Include both DB query reduction and Python-side savings in separate columns.
- Estimate impact based on: query count removed, how often the code runs per request, and whether it's in a hot path.

Then ask the user how they want to proceed with the fixes (all at once, one by one, etc.).

## Python profiling with @silk_profile

`get_python_profiles` requires `@silk_profile` decorators to be present — it returns no data on endpoints that haven't been annotated. Use this flow only when the endpoint is heavily Python-bound and you need function-level DB/Python timing that cProfile alone can't give you.

**Workflow:**

1. Call `get_cprofile_hotspots` first — it works without any decorators and shows which functions are most expensive.
2. If the hotspots point to a specific function worth deeper inspection, call `get_python_profiles`. If it returns no data, the function hasn't been annotated yet.
3. **Identify the right spots** to annotate — the function(s) flagged by cProfile hotspots, not the top-level view.
4. **Ask the user** if they want you to add the decorators.
5. If they agree: add `@silk_profile(name="<descriptive name>")` to each identified function and add the import `from silk.profiling.profiler import silk_profile` if not already present.
6. **Ask the user to hit the endpoint again**, then re-run `get_python_profiles` with the new `request_id`.

## Pinning analysis to a specific request

Discovery tools (`get_slow_requests`, `get_slow_queries`, `compare_requests`) include a
`request_id` field in their output. Pass that ID to any drill-down tool to ensure the
entire investigation targets the same request, regardless of newer traffic hitting the
same endpoint:

```
1. get_slow_requests()                              → note request_id, e.g. "abc-123"
2. get_request_time_breakdown(request_id="abc-123")
3. get_duplicate_queries(request_id="abc-123")
4. explain_slow_queries(request_id="abc-123")
```

Without `request_id`, drill-down tools fall back to the most recent request matching
`request_path` (original behaviour).

## Avoiding large MCP responses

Some tools (`get_query_sources`, `get_duplicate_queries`) can return very large payloads
that fill up context quickly. Follow these rules to stay scoped:

### Use cProfile as the map, not query sources

`get_cprofile_hotspots` is always the right starting point. It returns a short ranked
list (~20 functions) that immediately identifies which file/line is expensive. Use it as
the anchor for every investigation:

1. **`get_cprofile_hotspots` + `get_request_time_breakdown`** → run these together (both are small); identify the 2-3 expensive functions and confirm DB vs Python split
2. **Gate: if `python_pct > 60%`, skip `get_duplicate_queries` entirely** — the endpoint is Python-bound; go straight to reading code at the hotspot locations. DB-side tools will have minimal impact.
3. **`get_duplicate_queries`** (only if `db_pct > 40%`) → confirm which tables have N+1 (read only occurrences + template, skip the `examples` SQL). **Never call this in the same batch as step 1** — wait for the time breakdown result first.
4. **`get_query_sources(table_filter=...)`** → drill into only the specific tables flagged above
5. **Read the code** at the flagged locations with the `Read` tool

### Always use `table_filter` with `get_query_sources`

Never call `get_query_sources` without a `table_filter`. Identify the target table from
`get_duplicate_queries` or `get_cprofile_hotspots` first, then filter:

```
# Wrong — fetches all queries for the request
get_query_sources(request_id="abc-123")

# Right — scoped to one table at a time
get_query_sources(request_id="abc-123", table_filter="myapp_mymodel")
get_query_sources(request_id="abc-123", table_filter="myapp_relatedmodel")
```

### Rule of thumb

> If a tool result needs a Bash script to summarize it, the tool was called too broadly.

Narrow scope first with discovery tools, then drill down with filters. Never fetch
everything and summarize after.

## Notes

- `get_overfetched_fields` auto-resolves the serializer from the URL when DRF is installed.
  If it can't (e.g. dynamic serializer selection or DRF not available), it returns the raw
  SQL columns for manual comparison.
- `explain_slow_queries` runs `EXPLAIN ANALYZE` which executes the query — safe for
  SELECT only (writes are skipped automatically). Requires PostgreSQL.
- Adding `.only()` can cause extra queries if signals, permissions, or `__str__` access
  deferred fields. Always verify before applying.

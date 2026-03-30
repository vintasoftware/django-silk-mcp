# django-silk-mcp

An [MCP](https://modelcontextprotocol.io/) server that exposes [django-silk](https://github.com/jazzband/django-silk) profiling data as tools for any MCP-compatible AI coding assistant. Enables query-level investigation and optimization directly from your conversation — N+1 detection, EXPLAIN ANALYZE, over-fetch analysis, and Python profiling without leaving your editor.

## Requirements

- Python 3.11+
- Django 4.2+
- [django-silk](https://github.com/jazzband/django-silk) 5.0+ installed and active
- PostgreSQL (for `explain_slow_queries`)

## Installation

```bash
pip install django-silk-mcp
# or
uv add django-silk-mcp
```

For `get_overfetched_fields` serializer introspection (optional):

```bash
pip install "django-silk-mcp[drf]"
```

## Configuration

Add the MCP server to your project's `.mcp.json`:

**Direct execution (virtualenv / uv):**

```json
{
  "mcpServers": {
    "silk-profiler": {
      "command": "python",
      "args": ["-m", "django_silk_mcp"],
      "env": {
        "DJANGO_SETTINGS_MODULE": "myproject.settings.local"
      }
    }
  }
}
```

**Docker:**

```json
{
  "mcpServers": {
    "silk-profiler": {
      "command": "docker",
      "args": ["compose", "run", "--rm", "-i", "api", "python", "-m", "django_silk_mcp"],
      "env": {
        "DJANGO_SETTINGS_MODULE": "myproject.settings.local"
      }
    }
  }
}
```

## AI assistant skill

Install the skill to get guided workflows and tool reference in your AI assistant:

```bash
npx skills add vintasoftware/django-silk-mcp
```

## Tools

| Tool | Purpose |
|---|---|
| `get_most_expensive_endpoints` | Rank all endpoints by average DB time |
| `get_request_time_breakdown` | DB% vs Python% — confirm where time is spent |
| `get_duplicate_queries` | Detect N+1 patterns |
| `get_query_sources` | Which code lines triggered each query |
| `get_overfetched_fields` | SQL columns vs serializer fields — `.only()` candidates |
| `explain_slow_queries` | `EXPLAIN (ANALYZE, BUFFERS)` on slow SELECTs |
| `get_request_queries` | All SQL for a specific request |
| `get_slow_queries` | Slowest individual queries across all requests |
| `get_slow_requests` | Slowest HTTP requests |
| `compare_requests` | Before/after comparison with burst deduplication |
| `get_python_profiles` | `@silk_profile` decorated block timings |
| `get_cprofile_hotspots` | cProfile hotspots — no decorators needed |

## Usage

```bash
# Hit an endpoint first so Silk has data
curl http://localhost:8000/api/your-endpoint/

# Then ask your AI assistant
# "What are the slowest endpoints?"
# "Find N+1 queries in /api/your-endpoint/"
# "Run EXPLAIN on the slow queries for /api/your-endpoint/"
```

## Links

- [django-silk documentation](https://github.com/jazzband/django-silk)
- [MCP documentation](https://modelcontextprotocol.io/)
- [MCP-compatible AI assistants](https://modelcontextprotocol.io/clients)

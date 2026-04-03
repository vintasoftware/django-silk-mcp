from mcp_server.djangomcp import DjangoMCP


def create_server() -> DjangoMCP:
    mcp = DjangoMCP(name="silk-profiler", stateless=True)

    # Imports are deferred because tool modules import silk.models,
    # which requires django.setup() to have run first.
    from django_silk_mcp.tools import analysis, discovery, explain, overfetch, profiling

    discovery.register(mcp)
    analysis.register(mcp)
    explain.register(mcp)
    overfetch.register(mcp)
    profiling.register(mcp)

    return mcp

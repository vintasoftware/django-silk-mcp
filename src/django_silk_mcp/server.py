from mcp.server.fastmcp import FastMCP


def create_server() -> FastMCP:
    mcp = FastMCP("silk-profiler")

    # Imports are deferred because tool modules import silk.models,
    # which requires django.setup() to have run first.
    from django_silk_mcp.tools import analysis, discovery, explain, overfetch, profiling

    discovery.register(mcp)
    analysis.register(mcp)
    explain.register(mcp)
    overfetch.register(mcp)
    profiling.register(mcp)

    return mcp

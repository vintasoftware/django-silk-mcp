from asgiref.sync import sync_to_async
from mcp_server.djangomcp import DjangoMCP

_INSTRUCTIONS = (
  """
  This is the Silk Profiler MCP server. it exposes django-silk profiling data as tools
  for diagnosing and optimizing Django endpoints.

  REQUIRED FIRST STEP — NO EXCEPTIONS: You MUST call the silk_profiler_guide prompt
  before calling any other tool from this server.
  Do not skip this step even if you believe you already have enough context.
  Calling any other silk-mcp tool before silk_profiler_guide is an error.
  If you have already started an investigation without calling it,
  stop and call it now before proceeding.
  """
)


def create_server() -> DjangoMCP:
    mcp = DjangoMCP(name="silk-profiler", stateless=True, instructions=_INSTRUCTIONS)

    # Imports are deferred because tool/resource modules import silk.models,
    # which requires django.setup() to have run first.
    from django_silk_mcp.tools import analysis, discovery, explain, overfetch, profiling, prompts

    discovery.register(mcp)
    analysis.register(mcp)
    explain.register(mcp)
    overfetch.register(mcp)
    profiling.register(mcp)
    prompts.register(mcp)

    # FastMCP calls sync tool functions directly inside the async event loop created by
    # DjangoMCP, triggering Django's SynchronousOnlyOperation guard. Wrapping them with
    # sync_to_async moves each call to a thread pool, fixing all tools in one place.
    for tool in mcp._tool_manager._tools.values():
        if not tool.is_async:
            tool.fn = sync_to_async(tool.fn)
            tool.is_async = True

    return mcp

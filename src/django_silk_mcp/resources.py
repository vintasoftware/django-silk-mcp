import json

from asgiref.sync import sync_to_async
from mcp_server.djangomcp import DjangoMCP


def register(mcp: DjangoMCP) -> None:
    @mcp.resource(
        "silk://endpoints",
        name="silk_endpoints",
        title="Silk Endpoints",
        description="All recorded endpoints ranked by average DB time (top 50).",
        mime_type="application/json",
    )
    def list_endpoints() -> str:
        # Deferred import: silk.models requires django.setup() to have run first.
        from django.db.models import Avg, Count, F
        from silk.models import Request as SilkRequest

        from django_silk_mcp.helpers import _db_time_subquery

        qs = (
            SilkRequest.objects.annotate(db_time=_db_time_subquery())
            .values("path", "method")
            .annotate(
                avg_total_ms=Avg("time_taken"),
                avg_db_ms=Avg("db_time"),
                avg_queries=Avg("num_sql_queries"),
                request_count=Count("id"),
            )
            .order_by(F("avg_db_ms").desc(nulls_last=True))[:50]
        )
        rows = [
            {
                "path": r["path"],
                "method": r["method"],
                "avg_total_ms": round(float(r["avg_total_ms"] or 0), 2),
                "avg_db_ms": round(float(r["avg_db_ms"] or 0), 2),
                "avg_query_count": round(float(r["avg_queries"] or 0), 1),
                "request_count": r["request_count"],
            }
            for r in qs
        ]
        return json.dumps(rows, indent=2)

    @mcp.resource(
        "silk://requests/recent",
        name="silk_recent_requests",
        title="Recent Silk Requests",
        description="The 20 most recent HTTP requests recorded by silk, newest first.",
        mime_type="application/json",
    )
    def list_recent_requests() -> str:
        # Deferred import: silk.models requires django.setup() to have run first.
        from silk.models import Request as SilkRequest

        from django_silk_mcp.helpers import _db_time_subquery

        qs = SilkRequest.objects.annotate(db_time=_db_time_subquery()).order_by("-start_time")[:20]
        rows = [
            {
                "request_id": str(r.id),
                "path": r.path,
                "method": r.method,
                "total_ms": round(float(r.time_taken or 0), 2),
                "db_ms": round(float(r.db_time or 0), 2),
                "num_queries": r.num_sql_queries,
                "start_time": str(r.start_time),
            }
            for r in qs
        ]
        return json.dumps(rows, indent=2)

    @mcp.resource(
        "silk://requests/{id}",
        name="silk_request",
        title="Silk Request Detail",
        description="Full detail for a single silk-recorded request including all SQL queries.",
        mime_type="application/json",
    )
    async def get_request_detail(id: str) -> str:
        # FastMCP calls template resource functions directly in an async context, so Django
        # ORM calls must be pushed to a thread via sync_to_async to avoid the async guard.
        @sync_to_async
        def _query() -> str:
            # Deferred import: silk.models requires django.setup() to have run first.
            from silk.models import Request as SilkRequest
            from silk.models import SQLQuery as SilkSQLQuery

            req = SilkRequest.objects.filter(id=id).first()
            if req is None:
                raise ValueError(f"No silk request found with id={id!r}.")

            queries = list(
                SilkSQLQuery.objects.filter(request=req)
                .order_by("start_time")
                .values("time_taken", "query")
            )
            result = {
                "request_id": str(req.id),
                "path": req.path,
                "method": req.method,
                "total_ms": round(float(req.time_taken or 0), 2),
                "num_queries": req.num_sql_queries,
                "start_time": str(req.start_time),
                "queries": [
                    {
                        "time_ms": round(float(q["time_taken"]), 2),
                        "sql_preview": q["query"][:200] + ("..." if len(q["query"]) > 200 else ""),
                    }
                    for q in queries
                ],
            }
            return json.dumps(result, indent=2)

        return await _query()

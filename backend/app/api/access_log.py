"""Access log with route templates (ARCHITECTURE §6.2, M3_SPECIFICATION D-2).

Writes ``METHOD /api/v1/documents/{document_id} STATUS DURATIONms`` to the ``app.access``
logger: the route template, never the requested URL, query string, headers or body,
because parameters such as ``q`` may hold file names or SEP numbers. Requests that match
no route are logged as ``<unmatched>``.
"""

from __future__ import annotations

import logging
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("app.access")

UNMATCHED = "<unmatched>"


def route_template(scope: Scope) -> str:
    """``/api/v1/documents/{document_id}`` for the matched route, never raw values.

    FastAPI 0.166 keeps included routers nested, so ``scope["route"].path`` lacks the
    router prefix (``/health`` for ``/api/v1/health``). The prefix is recovered from the
    request path and any segment equal to a path parameter value is replaced by its name.
    """
    route = scope.get("route")
    if route is None:
        return UNMATCHED
    fmt = str(getattr(route, "path_format", None) or getattr(route, "path", ""))
    path = str(scope.get("path", ""))
    params = {k: str(v) for k, v in (scope.get("path_params") or {}).items()}
    try:
        formatted = fmt.format(**params)
    except (KeyError, IndexError, ValueError):
        return fmt
    if not formatted or not path.endswith(formatted):
        return fmt
    by_value = {v: k for k, v in params.items()}
    prefix = "/".join(
        "{" + by_value[seg] + "}" if seg in by_value else seg
        for seg in path[: len(path) - len(formatted)].split("/")
    )
    return prefix + fmt


class AccessLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 500  # an exception that escapes the app ends as 500

        async def send_wrapper(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            logger.info(
                "%s %s %d %.1fms",
                scope.get("method", "?"),
                route_template(scope),
                status,
                (time.perf_counter() - started) * 1000,
            )

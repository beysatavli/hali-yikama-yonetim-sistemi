import logging
from time import perf_counter

from starlette.types import ASGIApp, Message, Receive, Scope, Send


logger = logging.getLogger("uvicorn.error.api")


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        started = perf_counter()
        status = 500
        failure = None

        async def track_response(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, track_response)
        except Exception as error:
            failure = type(error).__name__
            raise
        finally:
            route = getattr(scope.get("route"), "path", "[unmatched]")
            level = logging.ERROR if failure else logging.WARNING if status >= 500 else logging.INFO
            logger.log(
                level, "method=%s route=%s status=%d duration_ms=%.1f error=%s",
                scope["method"], route, status, (perf_counter() - started) * 1000, failure or "-",
            )

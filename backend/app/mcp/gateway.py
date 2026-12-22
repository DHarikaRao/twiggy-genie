
from starlette.responses import JSONResponse

from app.mcp.server import AuthenticatedMCPApp


class MCPGateway:
    """
    ASGI gateway that gives each FastAPI lifespan a fresh MCP session manager.

    The MCP SDK's StreamableHTTPSessionManager is intentionally single-use.
    FastAPI TestClient can start and stop the same application repeatedly,
    so a new manager and HTTP app must be created for each lifespan.
    """

    def __init__(self, mcp_server):
        self.mcp_server = mcp_server
        self.app = None
        self.manager_context = None

    async def startup(self):
        if self.manager_context is not None:
            raise RuntimeError("MCP gateway is already running")

        # FastMCP caches its session manager. Reset that cached instance
        # after the previous lifespan has shut down.
        self.mcp_server._session_manager = None

        # Build a new Streamable HTTP app and session manager.
        mcp_http_app = self.mcp_server.streamable_http_app()
        manager = self.mcp_server.session_manager

        # Start the manager explicitly under the parent FastAPI lifespan.
        manager_context = manager.run()
        await manager_context.__aenter__()

        self.manager_context = manager_context
        self.app = AuthenticatedMCPApp(mcp_http_app)

    async def shutdown(self):
        if self.manager_context is not None:
            manager_context = self.manager_context
            self.manager_context = None

            try:
                await manager_context.__aexit__(None, None, None)
            finally:
                self.app = None

    async def __call__(self, scope, receive, send):
        if self.app is None:
            if scope["type"] == "http":
                response = JSONResponse(
                    {
                        "detail": "MCP service is not running"
                    },
                    status_code=503,
                )
                await response(scope, receive, send)
                return

            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1013})
                return

            raise RuntimeError("MCP gateway has not been started")

        await self.app(scope, receive, send)

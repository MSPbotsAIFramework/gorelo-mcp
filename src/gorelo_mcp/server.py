# Copyright 2026 MSPbots.ai
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""FastMCP factory and the per-request credential middleware."""

import contextvars
import json
import re
import uuid
from collections.abc import Callable

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from ._arguments import EnvelopeFastMCP
from .api_client import GoreloClient, GoreloCredentials
from .config import REGION_HOSTS

HEADER_API_KEY = "X-Gorelo-Api-Key"
HEADER_REGION = "X-Gorelo-Region"
REQUIRED_HEADERS = [HEADER_API_KEY, HEADER_REGION]

_PLACEHOLDER = re.compile(r"^\$\{.*\}$")

# Per-request isolation: the middleware sets these for the duration of one
# HTTP request and resets them in `finally`. Nothing credential-related is
# ever stored at module level.
_credentials_var: contextvars.ContextVar[GoreloCredentials | None] = contextvars.ContextVar("gorelo_credentials", default=None)
request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("gorelo_request_id", default="-")

INSTRUCTIONS = (
    "Gorelo is a combined PSA/RMM: service desk tickets for the MSP's clients, with clients, "
    "contacts, billing contracts, time tracking and the managed-device (RMM) asset inventory.\n"
    "Usage:\n"
    "- Find tickets: gorelo_list_tickets (query text, status/priority/type names, client, "
    "updated/created date range) -> gorelo_get_ticket.\n"
    "- Status/type/priority names: gorelo_list_ticket_statuses / _types resolve the ids "
    "gorelo_list_tickets and gorelo_create_ticket need; priority names are none/urgent/high/"
    "normal/low, no lookup call needed for those.\n"
    "- Who: gorelo_list_clients / _list_contacts give the client_id and contact_id other tools "
    "take; gorelo_list_contracts for billing contracts.\n"
    "- Time: gorelo_list_time_entries(ticket_ids, client_ids, user_ids, started_since/before).\n"
    "- Devices: gorelo_list_agent_assets / gorelo_get_agent_asset for the RMM-managed inventory.\n"
    "- Lists page with limit (default 50, max 200) and an opaque cursor from the previous page's "
    "next_cursor.\n"
    "Creating tickets, adding comments and logging time write to the live PSA: only when the "
    "user explicitly asks."
)


def get_client_from_context() -> GoreloClient | None:
    """The client for the current request, or None outside a request."""
    credentials = _credentials_var.get()
    if credentials is None:
        return None
    return GoreloClient(credentials)


def _clean(value: str | None) -> str | None:
    text = (value or "").strip()
    if not text or _PLACEHOLDER.match(text):
        return None
    return text


def _clean_region(value: str | None) -> str | None:
    text = _clean(value)
    if text is None:
        return None
    text = text.lower()
    return text if text in REGION_HOSTS else None


_PROBE = "probe-placeholder"


def _unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError
    return data


async def _probe_body(receive: Receive) -> bytes | None:
    """Accept a single, bounded MCP discovery message. Never dispatch a batch."""
    body = bytearray()
    while True:
        message = await receive()
        if message["type"] != "http.request":
            return None
        part = message.get("body", b"")
        if len(body) + len(part) > 16384:
            return None
        body.extend(part)
        if not message.get("more_body", False):
            break
    try:
        data = json.loads(body.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or data.get("jsonrpc") != "2.0" or not isinstance(data.get("params", {}), dict):
        return None
    if data.keys() - {"jsonrpc", "method", "params", "id"}:
        return None
    if data.get("method") == "notifications/initialized":
        return bytes(body) if "id" not in data else None
    if data.get("method") in ("initialize", "tools/list") and type(data.get("id")) in (int, str):
        return bytes(body)
    return None


class GatewayCredentialsMiddleware:
    """Reads the Gorelo API key and region on /mcp requests into the request context."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or not scope.get("path", "").startswith("/mcp"):
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        values = [request.headers.getlist(k) for k in REQUIRED_HEADERS]
        if any(v.strip() == _PROBE for group in values for v in group):
            body = None
            if (values == [[_PROBE], [_PROBE]] and scope.get("method") == "POST"
                    and scope["path"] == "/mcp" and not request.headers.get("content-encoding")):
                body = await _probe_body(receive)
            if body is None:
                await JSONResponse({"error": "Invalid credentials"}, status_code=401)(scope, receive, send)
                return
            pending = [body]

            async def replay():
                if pending:
                    return {"type": "http.request", "body": pending.pop(), "more_body": False}
                return await receive()

            token = _credentials_var.set(None)
            try:
                await self.app(scope, replay, send)
            finally:
                _credentials_var.reset(token)
            return

        api_key = _clean(request.headers.get(HEADER_API_KEY))
        region_raw = _clean(request.headers.get(HEADER_REGION))
        region = _clean_region(region_raw)
        missing = [] if api_key else [HEADER_API_KEY]
        if region_raw is None:
            missing.append(HEADER_REGION)
        elif region is None:
            await JSONResponse(
                {
                    "error": "Invalid credentials",
                    "message": f"{HEADER_REGION} must be one of: {', '.join(sorted(REGION_HOSTS))} (got {region_raw!r}).",
                    "required_headers": REQUIRED_HEADERS,
                },
                status_code=401,
            )(scope, receive, send)
            return
        if missing:
            await JSONResponse(
                {"error": "Missing credentials", "message": f"Missing header(s): {', '.join(missing)}", "required_headers": REQUIRED_HEADERS},
                status_code=401,
            )(scope, receive, send)
            return

        request_id = (request.headers.get("x-request-id") or "").strip()[:64] or uuid.uuid4().hex[:12]
        creds_token = _credentials_var.set(GoreloCredentials(region, api_key))
        rid_token = request_id_var.set(request_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _credentials_var.reset(creds_token)
            request_id_var.reset(rid_token)


def create_mcp_server(settings=None, check_grant=None) -> FastMCP:
    """Build the FastMCP server and register every tool."""
    mcp = EnvelopeFastMCP(
        name="gorelo-mcp",
        instructions=INSTRUCTIONS,
        # The service sits behind the gateway, so Host is never localhost;
        # DNS-rebinding protection would reject those requests with 421.
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
        stateless_http=True,
    )

    client_factory: Callable[[], GoreloClient | None] = get_client_from_context

    from .tools import assets, crm, finance, tickets, time_entries

    for module in (tickets, crm, finance, time_entries, assets):
        module.register(mcp, client_factory)

    from .tools import generated

    generated.register(mcp, client_factory, check_grant=check_grant)

    return mcp

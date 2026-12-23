"""Changes are sent once, never retried or redirected; an unclear answer is reported as unknown and not retryable."""
import json

import httpx
import pytest

from gorelo_mcp.api_client import GoreloApiError, GoreloClient, GoreloCredentials

CREDS = GoreloCredentials("us", "key-123")


def _client(handler):
    calls = []

    def wrapped(request):
        calls.append(request)
        return handler(request)

    return GoreloClient(CREDS, httpx.AsyncClient(transport=httpx.MockTransport(wrapped))), calls


@pytest.mark.asyncio
@pytest.mark.parametrize("response", [
    httpx.Response(500, json={"x": 1}),
    httpx.Response(502, text="bad gateway"),
    httpx.Response(302, headers={"Location": "http://elsewhere/"}),
    httpx.Response(200, content=b""),
    httpx.Response(200, text="<html>ok</html>"),
    httpx.Response(200, json={"IsSuccess": False, "Notifications": []}),
])
@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
async def test_unclear_answer_to_a_change_is_unknown(method, response):
    client, calls = _client(lambda r: response)
    with pytest.raises(GoreloApiError) as e:
        await client.request(method, "/v1/x", json_body={"a": 1})
    err = json.loads(e.value.to_envelope())["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("exc", [httpx.ReadTimeout, httpx.ConnectError, httpx.RemoteProtocolError])
async def test_timeout_or_disconnect_on_a_change_is_unknown_and_sent_once(exc):
    def boom(request):
        raise exc("x", request=request)

    client, calls = _client(boom)
    with pytest.raises(GoreloApiError) as e:
        await client.request("POST", "/v1/x", json_body={})
    err = json.loads(e.value.to_envelope())["error"]
    assert err["retryable"] is False and "Check in Gorelo" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_429_on_a_change_is_not_executed_and_retryable_but_not_resent_automatically():
    client, calls = _client(lambda r: httpx.Response(429, headers={"Retry-After": "0"}))
    with pytest.raises(GoreloApiError) as e:
        await client.request("POST", "/v1/x", json_body={})
    err = json.loads(e.value.to_envelope())["error"]
    assert err["retryable"] is True and "Nothing was changed" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_4xx_on_a_change_keeps_the_vendor_reason():
    body = {"IsSuccess": False, "Notifications": [{"Message": "Name is required", "Code": "Invalid"}]}
    client, _ = _client(lambda r: httpx.Response(400, json=body))
    with pytest.raises(GoreloApiError) as e:
        await client.request("POST", "/v1/x", json_body={})
    err = json.loads(e.value.to_envelope())["error"]
    assert "Name is required" in err["message"] and err["retryable"] is False


@pytest.mark.asyncio
async def test_204_and_json_answers_to_a_change_are_success():
    client, _ = _client(lambda r: httpx.Response(204))
    assert await client.request("DELETE", "/v1/x") is None
    client, _ = _client(lambda r: httpx.Response(200, json={"IsSuccess": True, "Data": {"Id": 1}}))
    assert (await client.request("POST", "/v1/x", json_body={}))["Data"]["Id"] == 1


@pytest.mark.asyncio
async def test_reads_still_retry_a_5xx():
    n = {"i": 0}

    def handler(request):
        n["i"] += 1
        return httpx.Response(503 if n["i"] == 1 else 200, json={"Data": []}, headers={"Retry-After": "0"})

    client, calls = _client(handler)
    assert (await client.request("GET", "/v1/x"))["Data"] == []
    assert len(calls) == 2


# --- hand-written write tools and withheld fields -------------------------------------------------
from gorelo_mcp.server import _credentials_var, create_mcp_server  # noqa: E402
from gorelo_mcp.tools import generated as G  # noqa: E402


async def _run(handler, tool, args, monkeypatch):
    calls = []

    async def send(client, request, **kw):
        calls.append(request)
        return handler(request)

    monkeypatch.setattr(httpx.AsyncClient, "send", send)
    token = _credentials_var.set(CREDS)
    try:
        res = await create_mcp_server().call_tool(tool, args)
    finally:
        _credentials_var.reset(token)
    content = res[0] if isinstance(res, tuple) else res
    return "".join(getattr(c, "text", str(c)) for c in content), calls


@pytest.mark.asyncio
@pytest.mark.parametrize("response", [httpx.Response(500, text="x"), httpx.Response(200, content=b""), httpx.Response(200, text="<html/>")])
async def test_old_comment_tool_reports_unknown_not_retryable(monkeypatch, response):
    text, calls = await _run(lambda r: response, "gorelo_add_ticket_comment",
                             {"ticket_id": "4f1c2a1e-0000-4000-8000-000000000001", "body": "hi"}, monkeypatch)
    err = json.loads(text)["error"]
    assert err["retryable"] is False and "may already have been carried out" in err["message"]
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_create_ticket_says_it_exists_when_the_second_step_fails(monkeypatch):
    def handler(r):
        if r.method == "POST":
            return httpx.Response(200, json={"IsSuccess": True, "Data": {"Id": "T-1"}})
        if r.url.path.endswith("/statuses"):
            return httpx.Response(200, json={"Data": [{"Id": 1, "Name": "New"}]})
        if r.url.path.endswith("/types"):
            return httpx.Response(200, json={"Data": [{"Id": 2, "Name": "Incident"}]})
        return httpx.Response(500, text="boom")

    text, _ = await _run(handler, "gorelo_create_ticket",
                         {"title": "t", "client_id": 1, "status_name_or_id": "New", "type_name_or_id": "Incident", "group_id": 1}, monkeypatch)
    out = json.loads(text)
    assert out["id"] == "T-1" and "do not create it again" in out["note"]


def test_withheld_fields_are_not_returned():
    data = {"Data": [{"Id": 1, "Name": "x", "UnitCost": 5, "UnitPrice": 9, "CustomFields": [{"Name": "a", "Value": "b"}],
                      "Attachments": [{"Name": "f", "Url": "https://h/f?token=abc"}], "RemoteUrl": "https://r", "Margin": 1}]}
    out = json.loads(G.render(data, frozenset()))
    row = out["Data"][0]
    assert row == {"Id": 1, "Name": "x", "UnitPrice": 9, "Attachments": [{"Name": "f"}]}


def test_more_withheld_keys_and_paging_hint():
    row = {"Id": 1, "AdminPassword": "p", "CustomProperties": {"a": 1}, "BillRate": 3, "DownloadUri": "u", "Hash": "h"}
    assert json.loads(G.render({"Data": [row]}, frozenset()))["Data"] == [{"Id": 1}]
    out = json.loads(G.render({"Data": [{"Id": i} for i in range(80)]}, frozenset({"page_size", "cursor"})))
    assert "page_size" in out["Data"][-1]["_truncated"]


@pytest.mark.asyncio
async def test_json_null_answer_to_a_change_is_unknown():
    client, _ = _client(lambda r: httpx.Response(200, text="null"))
    with pytest.raises(GoreloApiError) as e:
        await client.request("POST", "/v1/x", json_body={})
    assert json.loads(e.value.to_envelope())["error"]["retryable"] is False

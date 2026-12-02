"""GitHub #15: every Supervisor call goes through HA's client, never a raw token call.

HA 2026.12 raises "Deprecated use of the Supervisor API token" against an integration
that reads SUPERVISOR_TOKEN and calls http://supervisor/... itself; HA 2027.6.0 drops
it. The static leg is the regression gate: it reads the shipped source, so it goes RED
if any module reintroduces a raw call (it was red against 1.6.4: addon_bridge.py and
stream_resolve.py). The other legs pin what supervisor_client returns.
"""
from __future__ import annotations

import pathlib
import re
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from custom_components.dashie import supervisor_client

PKG = pathlib.Path(__file__).resolve().parent.parent / "custom_components" / "dashie"
RAW = re.compile(r'environ(?:\.get)?\(\s*["\']SUPERVISOR_TOKEN|["\']http://supervisor')


def test_no_module_calls_the_supervisor_with_the_raw_token():
    offenders = []
    for path in sorted(PKG.glob("*.py")):
        if path.name == "supervisor_client.py":
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("#"):
                continue
            if RAW.search(line):
                offenders.append(f"{path.name}:{n}: {line.strip()}")
    assert not offenders, "raw Supervisor calls (use supervisor_client):\n" + "\n".join(offenders)


def test_the_static_gate_can_see_a_raw_call():
    # Positive control: the pattern must match the two shapes 1.6.4 shipped.
    assert RAW.search('SUPERVISOR_TOKEN = os.environ.get("SUPERVISOR_TOKEN")')
    assert RAW.search('token = os.environ.get("SUPERVISOR_TOKEN", "")')
    assert RAW.search('"http://supervisor/addons",')
    assert not RAW.search("client = get_supervisor_client(hass)")


def _fake(monkeypatch, client):
    monkeypatch.setattr(supervisor_client, "_client", lambda _hass: client)


@pytest.mark.asyncio
async def test_no_supervisor_means_empty_answers_not_errors(monkeypatch):
    _fake(monkeypatch, None)
    assert await supervisor_client.list_addons(Mock()) == []
    assert await supervisor_client.addon_host(Mock(), "x_dashie") is None
    assert await supervisor_client.restart_addon(Mock(), "x_go2rtc") is False


@pytest.mark.asyncio
async def test_list_addons_maps_to_slug_and_name(monkeypatch):
    addons = SimpleNamespace(list=AsyncMock(return_value=[
        SimpleNamespace(slug="e55d11ca_dashie_ha_dev", name="Dashie for Home Assistant (Dev)"),
        SimpleNamespace(slug="a0d7b954_go2rtc", name="go2rtc"),
    ]))
    _fake(monkeypatch, SimpleNamespace(addons=addons))
    assert await supervisor_client.list_addons(Mock()) == [
        {"slug": "e55d11ca_dashie_ha_dev", "name": "Dashie for Home Assistant (Dev)"},
        {"slug": "a0d7b954_go2rtc", "name": "go2rtc"},
    ]


@pytest.mark.asyncio
async def test_addon_host_prefers_ip_then_hostname(monkeypatch):
    info = AsyncMock(side_effect=[
        SimpleNamespace(ip_address="172.30.33.4", hostname="e55d11ca-dashie"),
        SimpleNamespace(ip_address=None, hostname="e55d11ca-dashie"),
    ])
    _fake(monkeypatch, SimpleNamespace(addons=SimpleNamespace(addon_info=info)))
    assert await supervisor_client.addon_host(Mock(), "s") == "172.30.33.4"
    assert await supervisor_client.addon_host(Mock(), "s") == "e55d11ca-dashie"


@pytest.mark.asyncio
async def test_client_errors_become_empty_values(monkeypatch):
    boom = AsyncMock(side_effect=RuntimeError("supervisor down"))
    addons = SimpleNamespace(list=boom, addon_info=boom, restart_addon=boom)
    _fake(monkeypatch, SimpleNamespace(addons=addons))
    assert await supervisor_client.list_addons(Mock()) == []
    assert await supervisor_client.addon_host(Mock(), "s") is None
    assert await supervisor_client.restart_addon(Mock(), "s") is False


@pytest.mark.asyncio
async def test_restart_addon_calls_the_client(monkeypatch):
    restart = AsyncMock(return_value=None)
    _fake(monkeypatch, SimpleNamespace(addons=SimpleNamespace(restart_addon=restart)))
    assert await supervisor_client.restart_addon(Mock(), "a0d7b954_go2rtc") is True
    restart.assert_awaited_once_with("a0d7b954_go2rtc")

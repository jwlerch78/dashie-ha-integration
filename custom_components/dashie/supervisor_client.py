"""The one way this integration talks to the Supervisor: Home Assistant's own client.

Why this file exists (GitHub dashie-ha-integration#15): HA 2026.12 raises a repair,
"Deprecated use of the Supervisor API token", against any custom integration that
calls http://supervisor/... with the SUPERVISOR_TOKEN env var itself. Support for
that path ends in HA 2027.6.0. HA's client goes over the Supervisor's Unix socket
when there is one, so it sends no token at all (2026.12's get_supervisor_client).

Both callers go through here, so there is no second raw-HTTP copy to drift back:
addon_bridge.py (find the Dashie add-on) and stream_resolve.py (restart go2rtc).

get_supervisor_client exists from HA 2025.1.0, the floor hacs.json declares, and
the three client calls used below exist in the aiohasupervisor it pins (0.2.2b5).
Not on a Supervisor install (Core/Container), there is no Supervisor to ask, and
every function returns its empty value instead of raising.
"""
from __future__ import annotations

import logging

from homeassistant.core import HomeAssistant

_LOGGER = logging.getLogger(__name__)


def _client(hass: HomeAssistant):
    """HA's SupervisorClient, or None when this is not a Supervisor install."""
    try:
        from homeassistant.components.hassio import get_supervisor_client, is_hassio
    except ImportError:
        return None
    try:
        if not is_hassio(hass):
            return None
        return get_supervisor_client(hass)
    except Exception as err:  # noqa: BLE001 - hassio not set up yet, etc.
        _LOGGER.debug("Supervisor client unavailable: %s", err)
        return None


async def list_addons(hass: HomeAssistant) -> list[dict]:
    """Installed add-ons as [{"slug", "name"}]. Empty when there is no Supervisor."""
    client = _client(hass)
    if client is None:
        _LOGGER.debug("no Supervisor - cannot enumerate add-ons")
        return []
    try:
        addons = await client.addons.list()
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Supervisor add-on list failed: %s", err)
        return []
    return [{"slug": a.slug, "name": a.name} for a in addons]


async def addon_host(hass: HomeAssistant, slug: str) -> str | None:
    """The add-on's IP address (else hostname) on the Supervisor network."""
    client = _client(hass)
    if client is None:
        return None
    try:
        info = await client.addons.addon_info(slug)
    except Exception as err:  # noqa: BLE001
        _LOGGER.debug("Supervisor add-on info for %s failed: %s", slug, err)
        return None
    ip = getattr(info, "ip_address", None)
    return str(ip) if ip else (getattr(info, "hostname", None) or None)


async def restart_addon(hass: HomeAssistant, slug: str) -> bool:
    """Restart an add-on. False (and a warning) on any failure."""
    client = _client(hass)
    if client is None:
        _LOGGER.warning("Cannot restart add-on %s: no Supervisor on this install", slug)
        return False
    try:
        await client.addons.restart_addon(slug)
    except Exception as err:  # noqa: BLE001
        _LOGGER.warning("Failed to restart add-on %s: %s", slug, err)
        return False
    return True

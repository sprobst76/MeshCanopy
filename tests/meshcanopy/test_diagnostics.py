"""The diagnostics file must be safe to attach to a public issue."""

from __future__ import annotations

import json
from unittest.mock import patch

from fake_router import GOOD_TOKEN, NEW_TOKEN, FakeRouter, host
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meshcanopy.diagnostics import async_get_config_entry_diagnostics
from homeassistant.core import HomeAssistant


async def test_diagnostics(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    router.nodes["west"].online = False
    router.extra_hosts = [
        host("SECRET-SOUTH", 1, -80, "Private-Phone", "192.0.2.60")
    ]
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    result = await async_get_config_entry_diagnostics(hass, entry)

    firmware = "V1.0.0.44(13433)"
    assert result == {
        "driver": "tenda_nova",
        "version": "0.4.0",
        "last_update_ok": True,
        "error": None,
        "nodes": [
            {
                "node": 1,
                "online": True,
                "main": True,
                "model": "MW12v1",
                "firmware": firmware,
                "clients": 3,
                "clients_wifi": 0,
                "clients_wired": 3,
                "clients_weak": 0,
                "weakest_signal": None,
            },
            {
                "node": 2,
                "online": True,
                "main": False,
                "model": "MW12v1",
                "firmware": firmware,
                "clients": 3,
                "clients_wifi": 1,
                "clients_wired": 2,
                "clients_weak": 1,
                "weakest_signal": -80,
            },
            {
                "node": 3,
                "online": False,
                "main": False,
                "model": None,
                "firmware": None,
                "clients": 0,
                "clients_wifi": 0,
                "clients_wired": 0,
                "clients_weak": 0,
                "weakest_signal": None,
            },
        ],
        "signals_5ghz": {"node 1 -> 2": None, "node 1 -> 3": -50, "node 2 -> 1": None},
    }

    text = json.dumps(result, ensure_ascii=False)
    private = [
        GOOD_TOKEN,
        "SECRET",
        "127.0.0.1",
        "192.0.2.",
        "Nord",
        "Süd",
        "Private-Phone",
        entry.title,
    ]
    private += [entry.entry_id, *entry.runtime_data.data]
    for value in private:
        assert value not in text


async def test_diagnostics_name_the_error_class(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    async def error() -> tuple[bool, str | None, int]:
        result = await async_get_config_entry_diagnostics(hass, entry)
        return result["last_update_ok"], result["error"], len(result["nodes"])

    assert await error() == (False, None, 0)

    with patch("custom_components.meshcanopy.drivers.tenda_nova.PORT", 1):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
    assert await error() == (False, "MeshConnectionError", 0)

    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert await error() == (True, None, 3)

    router.token = NEW_TOKEN
    await entry.runtime_data.async_refresh()
    assert await error() == (False, "MeshAuthError", 3)

"""Tests for setup through the UI, reauthentication and reconfiguration."""

from __future__ import annotations

from unittest.mock import patch

from fake_router import BAD_TOKEN, GOOD_TOKEN, NEW_TOKEN, FakeRouter
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meshcanopy.const import CONF_DRIVER, DOMAIN, DRIVER_TENDA_NOVA
from custom_components.meshcanopy.drivers.tenda_nova import node_id
from homeassistant.config_entries import SOURCE_USER, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

HOST = "127.0.0.1"


async def _submit(hass: HomeAssistant, flow_id: str, token: str, host: str = HOST):
    result = await hass.config_entries.flow.async_configure(
        flow_id, {CONF_HOST: host, CONF_TOKEN: token}
    )
    await hass.async_block_till_done()
    return result


async def _start(hass: HomeAssistant) -> str:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {}
    return result["flow_id"]


async def test_user_flow_recovers_from_errors(
    hass: HomeAssistant, router: FakeRouter
) -> None:
    flow_id = await _start(hass)

    result = await _submit(hass, flow_id, "not-a-token")
    assert result["errors"] == {CONF_TOKEN: "invalid_token_format"}
    assert router.commands == []

    for host in ("router.example", "198.51.100.1"):
        result = await _submit(hass, flow_id, GOOD_TOKEN, host)
        assert result["errors"] == {"base": "invalid_host"}

    result = await _submit(hass, flow_id, BAD_TOKEN)
    assert result["errors"] == {CONF_TOKEN: "invalid_auth"}
    # The rejected token must not be sent back to the browser.
    assert BAD_TOKEN not in str([vars(key) for key in result["data_schema"].schema])

    with patch("custom_components.meshcanopy.drivers.tenda_nova.PORT", 1):
        result = await _submit(hass, flow_id, GOOD_TOKEN)
    assert result["errors"] == {"base": "cannot_connect"}

    router.login_status = 18
    result = await _submit(hass, flow_id, BAD_TOKEN)
    assert result["errors"] == {"base": "unsupported_response"}

    router.nodes["main"].main = False
    result = await _submit(hass, flow_id, GOOD_TOKEN)
    assert result["errors"] == {"base": "unsupported_response"}
    router.nodes["main"].main = True

    result = await _submit(hass, flow_id, f" {GOOD_TOKEN}\n")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Tenda Nova"
    assert result["data"] == {
        CONF_DRIVER: DRIVER_TENDA_NOVA,
        CONF_HOST: HOST,
        CONF_TOKEN: GOOD_TOKEN,
    }
    assert result["result"].unique_id == node_id(b"SECRET-MAIN")
    assert result["result"].state is ConfigEntryState.LOADED


async def test_same_host_is_rejected(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    result = await _submit(hass, await _start(hass), GOOD_TOKEN)
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_same_mesh_at_new_address_updates_entry(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_HOST: "192.0.2.99"}
    )
    result = await _submit(hass, await _start(hass), GOOD_TOKEN)
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == HOST
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_reauth_after_token_change(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.config_entries.flow.async_progress() == []

    router.token = NEW_TOKEN
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.west_connectivity").state == "unavailable"

    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["step_id"] == "reauth_confirm"

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOKEN: BAD_TOKEN}
    )
    assert result["errors"] == {CONF_TOKEN: "invalid_auth"}

    result = await hass.config_entries.flow.async_configure(
        flow["flow_id"], {CONF_TOKEN: NEW_TOKEN}
    )
    await hass.async_block_till_done()
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data == {
        CONF_DRIVER: DRIVER_TENDA_NOVA,
        CONF_HOST: HOST,
        CONF_TOKEN: NEW_TOKEN,
    }
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"


async def test_reauth_refuses_another_mesh(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    before = dict(entry.data)
    router.token = NEW_TOKEN
    router.nodes["main"].serial = "SECRET-OTHER"
    result = await entry.start_reauth_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_TOKEN: NEW_TOKEN}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data == before


async def test_reconfigure_keeps_or_replaces_the_token(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, CONF_HOST: "192.0.2.99"}
    )
    result = await entry.start_reconfigure_flow(hass)
    assert result["step_id"] == "reconfigure"
    fields = str([vars(key) for key in result["data_schema"].schema])
    assert "192.0.2.99" in fields
    assert GOOD_TOKEN not in fields

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: "router.example"}
    )
    assert result["errors"] == {"base": "invalid_host"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_TOKEN: BAD_TOKEN}
    )
    assert result["errors"] == {CONF_TOKEN: "invalid_auth"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: f" {HOST} "}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert (entry.data[CONF_HOST], entry.data[CONF_TOKEN]) == (HOST, GOOD_TOKEN)

    router.token = NEW_TOKEN
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST, CONF_TOKEN: NEW_TOKEN}
    )
    await hass.async_block_till_done()
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_TOKEN] == NEW_TOKEN
    assert entry.state is ConfigEntryState.LOADED


async def test_reconfigure_refuses_another_mesh(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    before = dict(entry.data)
    router.nodes["main"].serial = "SECRET-OTHER"
    result = await entry.start_reconfigure_flow(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_HOST: HOST}
    )
    assert result["reason"] == "unique_id_mismatch"
    assert entry.data == before


async def test_reauth_when_token_is_rejected_at_startup(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    router.token = NEW_TOKEN
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_ERROR
    (flow,) = hass.config_entries.flow.async_progress()
    assert flow["context"]["source"] == "reauth"

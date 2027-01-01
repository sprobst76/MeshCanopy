"""Tests for devices, entities and offline handling."""

from __future__ import annotations

from datetime import timedelta
import json
import logging
from pathlib import Path
import threading
from types import SimpleNamespace
from unittest.mock import patch

from fake_router import GOOD_TOKEN, FakeNode, FakeRouter, host
from freezegun import api as freezegun_api
from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

from custom_components.meshcanopy import async_remove_config_entry_device
from custom_components.meshcanopy.const import DOMAIN
from custom_components.meshcanopy.drivers.base import MAX_NODES
from custom_components.meshcanopy.drivers.tenda_nova import TendaNovaDriver, node_id
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

WEST = (DOMAIN, node_id(b"SECRET-WEST"))


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def refresh(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    await entry.runtime_data.async_refresh()
    await hass.async_block_till_done()


def states(hass: HomeAssistant) -> dict[str, str]:
    return {state.entity_id: state.state for state in hass.states.async_all()}


def device(hass: HomeAssistant, entry: MockConfigEntry) -> dr.DeviceEntry | None:
    """Return the west device."""
    return next(
        (
            item
            for item in dr.async_entries_for_config_entry(
                dr.async_get(hass), entry.entry_id
            )
            if WEST in item.identifiers
        ),
        None,
    )


async def test_entities(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    assert states(hass) == {
        "binary_sensor.nord_connectivity": "on",
        "binary_sensor.sud_connectivity": "on",
        "binary_sensor.west_connectivity": "on",
        "sensor.nord_clients": "3",
        "sensor.sud_clients": "2",
        "sensor.west_clients": "0",
        "sensor.nord_wi_fi_clients": "0",
        "sensor.sud_wi_fi_clients": "0",
        "sensor.west_wi_fi_clients": "0",
        "sensor.nord_wired_clients": "3",
        "sensor.sud_wired_clients": "2",
        "sensor.west_wired_clients": "0",
        "sensor.nord_weak_wi_fi_clients": "0",
        "sensor.sud_weak_wi_fi_clients": "0",
        "sensor.west_weak_wi_fi_clients": "0",
        "sensor.nord_weakest_wi_fi_signal": "unknown",
        "sensor.sud_weakest_wi_fi_signal": "unknown",
        "sensor.west_weakest_wi_fi_signal": "unknown",
        "sensor.nord_ip_address": "192.0.2.1",
        "sensor.sud_ip_address": "192.0.2.2",
        "sensor.west_ip_address": "192.0.2.3",
        # An RSSI of 0 is no signal strength.
        "sensor.nord_radio_reach_to_sud_5_ghz": "unknown",
        "sensor.sud_radio_reach_to_nord_5_ghz": "unknown",
        "sensor.nord_radio_reach_to_west_5_ghz": "-50",
        "sensor.west_radio_reach_to_nord_5_ghz": "-40",
    }
    west = device(hass, entry)
    assert (west.name, west.manufacturer, west.model, west.sw_version) == (
        "West",
        "Tenda",
        "MW12v1",
        "V1.0.0.44(13433)",
    )
    firmware = er.async_get(hass).async_get("sensor.west_firmware")
    assert firmware.disabled_by is er.RegistryEntryDisabler.INTEGRATION


async def test_german_names(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    hass.config.language = "de"
    await setup(hass, entry)
    state = hass.states.get("sensor.west_funkreichweite_zu_nord_5_ghz")
    assert state.name == "West Funkreichweite zu Nord (5 GHz)"
    assert hass.states.get("sensor.sud_clients").name == "Süd Clients"
    weak = hass.states.get("sensor.sud_schwache_wlan_clients")
    assert weak.name == "Süd Schwache WLAN-Clients"
    weakest = hass.states.get("sensor.sud_schwachstes_wlan_signal")
    assert weakest.name == "Süd Schwächstes WLAN-Signal"


@pytest.mark.parametrize(
    ("signals", "weak", "weakest"),
    [
        ([-74], "0", "-74"),
        ([-75], "1", "-75"),
        ([-76], "1", "-76"),
        ([-50, -80, -75], "2", "-80"),
        # One usable reading is enough.
        ([None, -60], "0", "-60"),
        # Without any, zero weak clients would be a false all-clear.
        ([None, 0, 5], "unknown", "unknown"),
        ([], "0", "unknown"),
    ],
)
async def test_weak_wifi_clients(
    hass: HomeAssistant,
    router: FakeRouter,
    entry: MockConfigEntry,
    signals: list[int | None],
    weak: str,
    weakest: str,
) -> None:
    router.extra_hosts = [host("SECRET-WEST", 1, signal) for signal in signals]
    # Neither wired nor unknown connections count, and mesh nodes are no clients.
    router.extra_hosts += [
        host("SECRET-WEST", 0, -90),
        host("SECRET-WEST", 7, -90),
        host("SECRET-WEST", 2, -90, ip=router.nodes["main"].ip),
    ]
    await setup(hass, entry)
    assert hass.states.get("sensor.west_weak_wi_fi_clients").state == weak
    state = hass.states.get("sensor.west_weakest_wi_fi_signal")
    assert state.state == weakest
    assert state.attributes["unit_of_measurement"] == "dBm"
    assert state.attributes["state_class"] == "measurement"


async def test_no_secrets_outside_the_config_entry(
    hass: HomeAssistant,
    router: FakeRouter,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    router.extra_hosts = [host("SECRET-WEST", 2, -80, "Private-Phone", "192.0.2.50")]
    await setup(hass, entry)
    assert entry.runtime_data.data[WEST[1]].client_list[0].name == "Private-Phone"
    router.token = "ef" * 16
    await refresh(hass, entry)
    visible = [
        caplog.text,
        str([state.as_dict() for state in hass.states.async_all()]),
        str(er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)),
        str(dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)),
        str([dict(state.attributes) for state in hass.states.async_all()]),
        str(entry.runtime_data.data),
        entry.title + entry.unique_id,
    ]
    for text in visible:
        for private in ("SECRET", GOOD_TOKEN, "Private-Phone", "192.0.2.50"):
            assert private not in text


@pytest.mark.usefixtures("enable_all_entities")
async def test_node_goes_offline_and_returns(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    router.nodes["west"].online = False
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.west_connectivity").state == "off"
    for key in (
        "clients",
        "weak_wi_fi_clients",
        "weakest_wi_fi_signal",
        "ip_address",
        "firmware",
        "radio_reach_to_nord_5_ghz",
    ):
        assert hass.states.get(f"sensor.west_{key}").state == "unavailable"
    # Empty fields of the offline node must not wipe the device.
    assert device(hass, entry).name == "West"
    assert device(hass, entry).sw_version == "V1.0.0.44(13433)"

    router.nodes["west"].online = True
    router.nodes["west"].firmware = "V2"
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"
    assert hass.states.get("sensor.west_firmware").state == "V2"
    assert device(hass, entry).sw_version == "V2"


async def test_node_disappears(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    west = router.nodes.pop("west")
    del router.nodes["main"].signals["SECRET-WEST"]
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.west_connectivity").state == "off"
    assert hass.states.get("sensor.west_clients").state == "unavailable"
    signal = "sensor.nord_radio_reach_to_west_5_ghz"
    assert hass.states.get(signal).state == "unknown"

    # The node is still known, and reported as offline, after a restart.
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.west_connectivity").state == "off"

    router.nodes["west"] = west
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"
    assert hass.states.get("sensor.west_radio_reach_to_nord_5_ghz").state == "-40"


async def test_node_offline_at_setup(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    router.nodes["west"].online = False
    await setup(hass, entry)
    prefix = f"tenda_{WEST[1][:4]}"
    assert device(hass, entry).name == f"Tenda {WEST[1][:4]}"
    assert hass.states.get(f"binary_sensor.{prefix}_connectivity").state == "off"
    assert hass.states.get(f"sensor.{prefix}_clients").state == "unavailable"
    # The sensor about it waits for its real name.
    assert not any(
        "sensor.nord_radio_reach_to_" + prefix in key for key in states(hass)
    )

    router.nodes["west"].online = True
    await refresh(hass, entry)
    assert device(hass, entry).name == "West"
    assert hass.states.get(f"binary_sensor.{prefix}_connectivity").state == "on"
    signal = "sensor.nord_radio_reach_to_west_5_ghz"
    assert hass.states.get(signal).state == "-50"


async def test_signal_sensor_for_an_unnamed_neighbor(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    """A node without own name appears under its device name."""
    router.nodes["west"].name = "Nova_SECRET-WEST"
    await setup(hass, entry)
    signal = f"sensor.nord_radio_reach_to_tenda_{WEST[1][:4]}_5_ghz"
    assert hass.states.get(signal).state == "-50"


async def test_signal_sensor_uses_the_name_given_by_the_user(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    dr.async_get(hass).async_update_device(device(hass, entry).id, name_by_user="Attic")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    state = hass.states.get("sensor.nord_radio_reach_to_west_5_ghz")
    assert state.name == "Nord Radio reach to Attic (5 GHz)"


async def test_new_node_is_added(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    router.nodes["east"] = FakeNode("SECRET-EAST", "Ost", "192.0.2.4")
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.ost_connectivity").state == "on"


async def test_changing_nodes_cannot_create_unlimited_devices(
    hass: HomeAssistant,
    router: FakeRouter,
    entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    await setup(hass, entry)
    for poll in range(4):
        for index in range(20):
            router.nodes[f"extra{index}"] = FakeNode(
                f"SECRET-{poll}-{index}", f"Extra {poll} {index}", "192.0.2.9"
            )
        await refresh(hass, entry)
    registry = dr.async_get(hass)
    devices = dr.async_entries_for_config_entry(registry, entry.entry_id)
    assert len(devices) == MAX_NODES
    assert len(entry.runtime_data.node_ids()) == MAX_NODES
    assert caplog.text.count("Ignoring new mesh nodes") == 1
    # Known nodes keep working.
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"


async def test_only_missing_nodes_can_be_deleted(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    assert not await async_remove_config_entry_device(hass, entry, device(hass, entry))

    west = router.nodes.pop("west")
    await refresh(hass, entry)
    assert await async_remove_config_entry_device(hass, entry, device(hass, entry))
    dr.async_get(hass).async_remove_device(device(hass, entry).id)
    await refresh(hass, entry)
    assert device(hass, entry) is None
    assert hass.states.get("binary_sensor.west_connectivity") is None

    router.nodes["west"] = west
    await refresh(hass, entry)
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"
    assert hass.states.get("sensor.west_radio_reach_to_nord_5_ghz").state == "-40"


async def test_router_outage_and_recovery(
    hass: HomeAssistant,
    router: FakeRouter,
    entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # freezegun picks the real or the frozen clock depending on the call stack,
    # which would mix both within the driver's deadline.
    for module in ("tenda_nova", "wire"):
        monkeypatch.setattr(
            f"custom_components.meshcanopy.drivers.{module}.time",
            SimpleNamespace(monotonic=freezegun_api.real_monotonic),
        )
    await setup(hass, entry)

    async def poll() -> None:
        freezer.tick(timedelta(seconds=61))
        async_fire_time_changed(hass)
        await hass.async_block_till_done(wait_background_tasks=True)

    with patch("custom_components.meshcanopy.drivers.tenda_nova.PORT", 1):
        await poll()
        assert set(states(hass).values()) == {"unavailable"}
    # An outage is not a rejected token.
    assert hass.config_entries.flow.async_progress() == []
    await poll()
    assert hass.states.get("binary_sensor.west_connectivity").state == "on"


async def test_setup_retries_when_unreachable(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    with patch("custom_components.meshcanopy.drivers.tenda_nova.PORT", 1):
        await setup(hass, entry)
    assert entry.state is ConfigEntryState.SETUP_RETRY


async def test_unload(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    await setup(hass, entry)
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_socket_code_runs_outside_the_event_loop(
    hass: HomeAssistant, router: FakeRouter, entry: MockConfigEntry
) -> None:
    threads = []
    original = TendaNovaDriver.fetch

    def fetch(self: TendaNovaDriver):
        threads.append(threading.current_thread())
        return original(self)

    with patch.object(TendaNovaDriver, "fetch", fetch):
        await setup(hass, entry)
    assert threads
    assert threading.main_thread() not in threads


def test_translations_have_the_same_keys() -> None:
    def keys(value: object, path: str = "") -> set[str]:
        if not isinstance(value, dict):
            return {path}
        return {key for k, v in value.items() for key in keys(v, f"{path}.{k}")}

    folder = Path(__file__).parents[2] / "custom_components/meshcanopy"
    english, german = (
        json.loads((folder / f"translations/{language}.json").read_text("utf-8"))
        for language in ("en", "de")
    )
    assert keys(english) == keys(german)
    icons = json.loads((folder / "icons.json").read_text("utf-8"))
    assert icons["entity"]["sensor"].keys() == english["entity"]["sensor"].keys()

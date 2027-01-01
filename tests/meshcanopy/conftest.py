"""Fixtures: real Home Assistant core talking TCP to a fake router."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import patch

from fake_router import GOOD_TOKEN, FakeRouter
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.meshcanopy.const import CONF_DRIVER, DOMAIN, DRIVER_TENDA_NOVA
from custom_components.meshcanopy.drivers.tenda_nova import node_id
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant

HOST = "127.0.0.1"


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations: None) -> None:
    """Let Home Assistant load custom_components."""


@pytest.fixture
def router(socket_enabled: None) -> Iterator[FakeRouter]:
    """Run a fake router and point the driver at its port."""
    fake = FakeRouter()
    with patch("custom_components.meshcanopy.drivers.tenda_nova.PORT", fake.port):
        yield fake
    fake.close()


@pytest.fixture
def enable_all_entities() -> Iterator[None]:
    """Enable entities that are disabled by default."""
    with patch(
        "homeassistant.helpers.entity.Entity.entity_registry_enabled_default", True
    ):
        yield


@pytest.fixture
def entry(hass: HomeAssistant) -> MockConfigEntry:
    """Return a config entry for the fake router."""
    config_entry = MockConfigEntry(
        domain=DOMAIN,
        title="Tenda Nova",
        unique_id=node_id(b"SECRET-MAIN"),
        data={
            CONF_DRIVER: DRIVER_TENDA_NOVA,
            CONF_HOST: HOST,
            CONF_TOKEN: GOOD_TOKEN,
        },
    )
    config_entry.add_to_hass(hass)
    return config_entry

"""Read-only integration for mesh Wi-Fi systems."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntry

from .const import DOMAIN
from .coordinator import MeshConfigEntry, MeshCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.SENSOR]


async def async_setup_entry(hass: HomeAssistant, entry: MeshConfigEntry) -> bool:
    """Set up the mesh from a config entry."""
    coordinator = MeshCoordinator(hass, entry)
    # Set before the first refresh so that diagnostics can report why it failed.
    entry.runtime_data = coordinator
    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: MeshConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, entry: MeshConfigEntry, device: DeviceEntry
) -> bool:
    """Allow deleting nodes that are no longer part of the mesh."""
    if entry.state is not ConfigEntryState.LOADED:
        return False  # Unknown which nodes exist.
    return not any(
        domain == DOMAIN and identifier in entry.runtime_data.data
        for domain, identifier in device.identifiers
    )

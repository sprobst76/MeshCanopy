"""Polling coordinator for the MeshCanopy integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import DOMAIN, SCAN_INTERVAL
from .drivers.base import MAX_NODES, MeshAuthError, MeshDriver, MeshError, MeshNode
from .drivers.tenda_nova import TendaNovaDriver

_LOGGER = logging.getLogger(__name__)

type MeshConfigEntry = ConfigEntry[MeshCoordinator]


class MeshCoordinator(DataUpdateCoordinator[dict[str, MeshNode]]):
    """Fetches all mesh nodes and keeps their devices up to date."""

    config_entry: MeshConfigEntry

    def __init__(self, hass: HomeAssistant, entry: MeshConfigEntry) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self._driver: MeshDriver = TendaNovaDriver(
            entry.data[CONF_HOST], entry.data[CONF_TOKEN]
        )
        self._limit_logged = False

    async def _async_update_data(self) -> dict[str, MeshNode]:
        try:
            nodes = await self.hass.async_add_executor_job(self._driver.fetch)
        except MeshAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except MeshError as err:
            raise UpdateFailed(str(err)) from err
        nodes = self._limit_nodes(nodes)
        self._sync_devices(nodes)
        return nodes

    def _devices(self) -> dict[str, dr.DeviceEntry]:
        """Return the registered devices of this entry by node id."""
        return {
            identifier: device
            for device in dr.async_entries_for_config_entry(
                dr.async_get(self.hass), self.config_entry.entry_id
            )
            for domain, identifier in device.identifiers
            if domain == DOMAIN
        }

    @callback
    def _limit_nodes(self, nodes: dict[str, MeshNode]) -> dict[str, MeshNode]:
        """Ignore new nodes once the entry has MAX_NODES devices.

        The driver limits a single response only. Without this, changing responses
        could add new devices with every poll.
        """
        known = self._devices()
        new = [node_id for node_id in nodes if node_id not in known]
        ignored = set(new[max(0, MAX_NODES - len(known)) :])
        if ignored and not self._limit_logged:
            _LOGGER.warning(
                "Ignoring new mesh nodes: the limit of %s devices is reached. "
                "Delete devices of nodes that no longer exist",
                MAX_NODES,
            )
        self._limit_logged = bool(ignored)
        return {key: node for key, node in nodes.items() if key not in ignored}

    def _fallback_name(self, node_id: str) -> str:
        return f"{self._driver.manufacturer} {node_id[:4]}"

    @callback
    def _sync_devices(self, nodes: dict[str, MeshNode]) -> None:
        """Create or update one device per node.

        Offline nodes report empty fields; those must not overwrite known values.
        """
        registry = dr.async_get(self.hass)
        known = self._devices()
        for node in nodes.values():
            info = {
                "name": node.name,
                "model": node.model,
                "sw_version": node.firmware,
            }
            if node.id not in known:
                info["name"] = node.name or self._fallback_name(node.id)
            registry.async_get_or_create(
                config_entry_id=self.config_entry.entry_id,
                identifiers={(DOMAIN, node.id)},
                manufacturer=self._driver.manufacturer,
                **{key: value for key, value in info.items() if value},
            )

    def node_ids(self) -> set[str]:
        """Return all nodes, including known ones missing from the latest answer."""
        return set(self._devices()) | set(self.data)

    def node_names(self) -> dict[str, str]:
        """Return the display names of all nodes whose name is settled.

        A node that was offline since its first appearance only has a fallback name.
        It is left out until it is online, because it may still report its real one.
        """
        names = {}
        for node_id, device in self._devices().items():
            node = self.data.get(node_id)
            if (node and node.online) or device.name != self._fallback_name(node_id):
                names[node_id] = device.name_by_user or device.name or ""
        return names

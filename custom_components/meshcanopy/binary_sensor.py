"""Online state of the mesh nodes."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import MeshConfigEntry
from .entity import MeshEntity, async_track_entities

# The coordinator does all updates.
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeshConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up one online sensor per node."""
    coordinator = entry.runtime_data
    async_track_entities(
        entry,
        async_add_entities,
        lambda: {(node_id,) for node_id in coordinator.node_ids()},
        lambda node_id: [MeshOnlineSensor(coordinator, node_id, "online")],
    )


class MeshOnlineSensor(MeshEntity, BinarySensorEntity):
    """Whether a node is online. Nodes missing from the mesh count as offline."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    @property
    def is_on(self) -> bool:
        """Return true if the node is online."""
        return self.node is not None and self.node.online

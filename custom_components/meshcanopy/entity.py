"""Shared entity code for the MeshCanopy integration."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import MeshConfigEntry, MeshCoordinator
from .drivers.base import MeshNode


class MeshEntity(CoordinatorEntity[MeshCoordinator]):
    """Base entity belonging to one mesh node."""

    _attr_has_entity_name = True

    def __init__(
        self, coordinator: MeshCoordinator, node_id: str, unique_suffix: str
    ) -> None:
        """Initialize the entity."""
        super().__init__(coordinator)
        self._node_id = node_id
        self._attr_unique_id = f"{node_id}_{unique_suffix}"
        # Name, model and firmware are maintained by the coordinator.
        self._attr_device_info = DeviceInfo(identifiers={(DOMAIN, node_id)})

    @property
    def node(self) -> MeshNode | None:
        """Return the node, or None if it is missing from the mesh."""
        return self.coordinator.data.get(self._node_id)


@callback
def async_track_entities(
    entry: MeshConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    wanted_keys: Callable[[], set[tuple[str, ...]]],
    create: Callable[..., Iterable[Entity]],
) -> None:
    """Add entities now and whenever an update brings up new keys.

    The first element of a key is the id of the node owning the entities.
    """
    coordinator = entry.runtime_data
    added: set[tuple[str, ...]] = set()

    @callback
    def update() -> None:
        # Forget deleted nodes so that they are added again if they come back.
        node_ids = coordinator.node_ids()
        added.difference_update([key for key in added if key[0] not in node_ids])
        new = wanted_keys() - added
        added.update(new)
        if new:
            async_add_entities([entity for key in new for entity in create(*key)])

    update()
    entry.async_on_unload(coordinator.async_add_listener(update))

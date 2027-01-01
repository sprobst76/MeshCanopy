"""Sensors of the mesh nodes."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import SIGNAL_STRENGTH_DECIBELS_MILLIWATT, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import WEAK_SIGNAL
from .coordinator import MeshConfigEntry, MeshCoordinator
from .drivers.base import MeshNode
from .entity import MeshEntity, async_track_entities

# The coordinator does all updates.
PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class MeshSensorDescription(SensorEntityDescription):
    """Describes a sensor that reads one field of a node."""

    value: Callable[[MeshNode], str | int | None]


def _wifi_signals(node: MeshNode) -> list[int] | None:
    """Return the measured signals of the node's Wi-Fi clients.

    None if there are Wi-Fi clients but not one reading: zero weak clients would
    then be a false all-clear.
    """
    wifi = [client for client in node.client_list if client.band is not None]
    signals = [client.signal for client in wifi if client.signal is not None]
    return None if wifi and not signals else signals


def weak_clients(node: MeshNode) -> int | None:
    """Return the number of Wi-Fi clients with a weak signal."""
    signals = _wifi_signals(node)
    if signals is None:
        return None
    return sum(signal <= WEAK_SIGNAL for signal in signals)


def weakest_signal(node: MeshNode) -> int | None:
    """Return the lowest signal of a Wi-Fi client in dBm."""
    return min(_wifi_signals(node) or (), default=None)


SENSORS = (
    MeshSensorDescription(
        key="clients",
        translation_key="clients",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda node: node.clients,
    ),
    MeshSensorDescription(
        key="clients_wifi",
        translation_key="clients_wifi",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda node: node.clients_wifi,
    ),
    MeshSensorDescription(
        key="clients_wired",
        translation_key="clients_wired",
        state_class=SensorStateClass.MEASUREMENT,
        value=lambda node: node.clients_wired,
    ),
    MeshSensorDescription(
        key="clients_weak",
        translation_key="clients_weak",
        state_class=SensorStateClass.MEASUREMENT,
        value=weak_clients,
    ),
    MeshSensorDescription(
        key="weakest_signal",
        translation_key="weakest_signal",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        state_class=SensorStateClass.MEASUREMENT,
        value=weakest_signal,
    ),
    MeshSensorDescription(
        key="ip",
        translation_key="ip",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda node: node.ip,
    ),
    # The device page shows the firmware anyway.
    MeshSensorDescription(
        key="firmware",
        translation_key="firmware",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda node: node.firmware,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MeshConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up node sensors and one signal sensor per node and neighbor."""
    coordinator = entry.runtime_data

    def signal_pairs() -> set[tuple[str, ...]]:
        # The entity name contains the neighbor's name, so wait until it is settled.
        names = coordinator.node_names()
        return {
            (node.id, neighbor_id)
            for node in coordinator.data.values()
            for neighbor_id in node.signals_5ghz
            if neighbor_id in names
        }

    async_track_entities(
        entry,
        async_add_entities,
        lambda: {(node_id,) for node_id in coordinator.node_ids()},
        lambda node_id: [
            MeshSensor(coordinator, node_id, description) for description in SENSORS
        ],
    )
    async_track_entities(
        entry,
        async_add_entities,
        signal_pairs,
        lambda node_id, neighbor_id: [
            MeshSignalSensor(
                coordinator,
                node_id,
                neighbor_id,
                coordinator.node_names()[neighbor_id],
            )
        ],
    )


class MeshNodeSensor(MeshEntity, SensorEntity):
    """Base for values that only exist while the node is online."""

    @property
    def available(self) -> bool:
        """Return false for offline nodes, which report zeros and empty fields."""
        return super().available and self.node is not None and self.node.online


class MeshSensor(MeshNodeSensor):
    """A sensor reading one field of a node."""

    entity_description: MeshSensorDescription

    def __init__(
        self,
        coordinator: MeshCoordinator,
        node_id: str,
        description: MeshSensorDescription,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, node_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> str | int | None:
        """Return the value."""
        return self.entity_description.value(self.node) if self.node else None


class MeshSignalSensor(MeshNodeSensor):
    """5 GHz signal of a neighbor node; unknown if there is no usable reading."""

    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_translation_key = "signal_5ghz"

    def __init__(
        self,
        coordinator: MeshCoordinator,
        node_id: str,
        neighbor_id: str,
        neighbor_name: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator, node_id, f"signal_5ghz_{neighbor_id}")
        self._neighbor_id = neighbor_id
        self._attr_translation_placeholders = {"neighbor": neighbor_name}

    @property
    def native_value(self) -> int | None:
        """Return the RSSI in dBm."""
        return self.node.signals_5ghz.get(self._neighbor_id) if self.node else None

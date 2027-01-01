"""Diagnostics download, built as an allow list.

People attach this file to public issues. It must never contain the token, the
address, IP addresses, node names, ids or the entry title.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

from .const import CONF_DRIVER, DOMAIN
from .coordinator import MeshConfigEntry, MeshCoordinator
from .sensor import weak_clients, weakest_signal


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: MeshConfigEntry
) -> dict[str, Any]:
    """Return the diagnostics of a config entry."""
    integration = await async_get_integration(hass, DOMAIN)
    # The coordinator is missing after unloading, its data until the first success.
    coordinator: MeshCoordinator | None = getattr(entry, "runtime_data", None)
    nodes = (coordinator.data if coordinator else None) or {}
    error = coordinator.last_exception if coordinator else None
    numbers = {node_id: number for number, node_id in enumerate(nodes, 1)}
    return {
        "driver": entry.data[CONF_DRIVER],
        "version": str(integration.version),
        "last_update_ok": bool(coordinator and coordinator.last_update_success),
        # The class only. The cause is the driver's error, which says more.
        "error": type(error.__cause__ or error).__name__ if error else None,
        "nodes": [
            {
                "node": numbers[node.id],
                "online": node.online,
                "main": node.is_main,
                "model": node.model,
                "firmware": node.firmware,
                "clients": node.clients,
                "clients_wifi": node.clients_wifi,
                "clients_wired": node.clients_wired,
                "clients_weak": weak_clients(node),
                "weakest_signal": weakest_signal(node),
            }
            for node in nodes.values()
        ],
        "signals_5ghz": {
            f"node {numbers[node.id]} -> {numbers[neighbor_id]}": rssi
            for node in nodes.values()
            for neighbor_id, rssi in node.signals_5ghz.items()
            if neighbor_id in numbers
        },
    }

"""The blueprint must load and run with the real automation integration."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
import shutil

from pytest_homeassistant_custom_component.common import (
    async_fire_time_changed,
    async_mock_service,
)

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util

BLUEPRINT = "automation/meshcanopy/node_offline.yaml"
SOURCE = Path(__file__).parents[2] / "blueprints" / BLUEPRINT


async def test_node_offline_blueprint(hass: HomeAssistant, tmp_path: Path) -> None:
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints" / BLUEPRINT
    target.parent.mkdir(parents=True)
    shutil.copy(SOURCE, target)

    calls = async_mock_service(hass, "test", "notify")
    nodes = ["binary_sensor.west", "binary_sensor.south"]
    for node in nodes:
        hass.states.async_set(node, "on")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "use_blueprint": {
                    "path": "meshcanopy/node_offline.yaml",
                    "input": {
                        "nodes": nodes,
                        "minutes": 3,
                        "actions": [
                            {
                                "action": "test.notify",
                                "data": {"message": "{{ node_name }} {{ minutes }}"},
                            }
                        ],
                    },
                }
            }
        },
    )
    await hass.async_block_till_done()

    async def wait(minutes: float) -> None:
        async_fire_time_changed(hass, dt_util.utcnow() + timedelta(minutes=minutes))
        await hass.async_block_till_done()

    # An outage of the main node and a short dropout do not count.
    hass.states.async_set("binary_sensor.south", "unavailable")
    hass.states.async_set("binary_sensor.west", "off")
    await hass.async_block_till_done()
    await wait(2)
    assert calls == []
    hass.states.async_set("binary_sensor.west", "on")
    await wait(10)
    assert calls == []

    for node in nodes:
        hass.states.async_set(node, "off")
    await hass.async_block_till_done()
    await wait(3.1)
    # Without a device, the entity id stands in for the name.
    assert sorted(call.data["message"] for call in calls) == [
        "binary_sensor.south 3",
        "binary_sensor.west 3",
    ]

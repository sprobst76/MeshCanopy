"""The example dashboards must only use entities the integration creates."""

from __future__ import annotations

from pathlib import Path
import re

from fake_router import FakeRouter
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import yaml

from homeassistant.core import HomeAssistant

EXAMPLES = Path(__file__).parents[2] / "examples"


@pytest.mark.parametrize(("language", "node"), [("en", "Node"), ("de", "Knoten")])
async def test_example_dashboard(
    hass: HomeAssistant,
    router: FakeRouter,
    entry: MockConfigEntry,
    language: str,
    node: str,
) -> None:
    hass.config.language = language
    router.nodes["main"].name = f"{node} 1"
    router.nodes["west"].name = f"{node} 2"
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    text = (EXAMPLES / f"dashboard.{language}.yaml").read_text(encoding="utf-8")
    assert yaml.safe_load(text)["views"]
    used = set(re.findall(r"\b(?:binary_)?sensor\.\w+", text))
    assert used
    assert used <= set(hass.states.async_entity_ids())

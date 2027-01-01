"""Consistency of versions, translated documents and links."""

import json
from pathlib import Path
import re
import tomllib

ROOT = Path(__file__).parents[2]


def test_versions_match() -> None:
    manifest = json.loads((ROOT / "custom_components/meshcanopy/manifest.json").read_text())
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())
    changelog = re.search(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(), re.M)
    assert changelog
    assert manifest["version"] == project["project"]["version"] == changelog[1]


def test_documents_exist_in_both_languages() -> None:
    names = {lang: {p.name for p in (ROOT / "docs" / lang).glob("*.md")} for lang in ("en", "de")}
    assert names["en"] == names["de"]


def test_relative_links_resolve() -> None:
    documents = list(ROOT.glob("*.md"))
    for folder in ("docs", "examples", "wiki"):
        documents += (ROOT / folder).rglob("*.md")
    broken = [
        f"{document.relative_to(ROOT)}: {target}"
        for document in documents
        if document.name != "CLAUDE.local.md"
        for target in re.findall(r"\]\((?!https?:|mailto:|#)([^)#\s]+)", document.read_text())
        if not (document.parent / target).exists()
    ]
    assert not broken

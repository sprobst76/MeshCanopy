# MeshCanopy: development rules (v1.2, 2027-01-01)

Local, read-only Home Assistant integration for mesh Wi-Fi systems (domain `meshcanopy`), currently Tenda Nova,
tested on the MW12. Public repository: <https://github.com/sprobst76/MeshCanopy>.

Current knowledge: [wiki/index.md](wiki/index.md), upkeep rules: [wiki/README.md](wiki/README.md). Read before
working, update afterwards.

## Public and private

- Everything committed is public. Knowledge about a specific network belongs in `private/`
  (gitignored, its own local Git repo) or in `CLAUDE.local.md` (gitignored).
- Never commit: tokens, captures, serial numbers (not even parts), MAC addresses, real IP addresses or the IP
  range in use, names of rooms, nodes and people, host names, local paths, router, provider and contract data,
  measurements from a real mesh. Test conditions are fine: model, firmware, Home Assistant version.
- Examples: `192.0.2.x` or `<IP>`, MACs from `00:00:5E:00:53:xx`, made-up node names.
- Check `git diff --cached` for this before every commit. Commit messages are public too.

## Code

- Read commands only. Do not add write commands to `READ_COMMANDS` in `drivers/tenda_nova.py`.
- Router responses are untrusted: keep the limits and the cleaning
  ([docs/en/hardening_v1.1.md](docs/en/hardening_v1.1.md)).
- Never print or log tokens and serial numbers. Do not read or display `.env`.
- Protocol code exists only in `custom_components/meshcanopy/drivers/`; `tools/tenda_probe.py` imports it. Keep
  `drivers/` free of Home Assistant and third-party imports and compatible with Python 3.12.
- Diagnostics are an allow list. Never add names, addresses, ids or the token.
- Keep the domain, entity ids and device identifiers stable, installations depend on them.
- Do not look at or take code from the MW6 integrations (no license file as of 2027-01-01).

## Checks

```
uv run pytest
uv run ruff check
```

CI (`.github/workflows/validate.yml`) also runs hassfest, the HACS validation and a secret scan
(`.gitleaks.toml`). Pin actions to commit SHAs.

## Conventions

- Code, commits, wiki, `CHANGELOG.md` and `CONTRIBUTING.md` in English.
- All other public documentation in English and German with equal content; change both together:
  `X.md` / `X.de.md` in the root and `examples/`, same file name in `docs/en/` and `docs/de/`.
- Documents in `docs/` carry the version in the file name and in the text, and cite sources.
- New version: update `manifest.json`, `pyproject.toml`, `uv.lock`, `CHANGELOG.md`, both READMEs and the affected
  documents.
- Test statements must be exact: simulated router, real device, or real Home Assistant, each with the version.

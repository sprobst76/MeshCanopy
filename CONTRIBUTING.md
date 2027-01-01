# Contributing

## Never publish

Issues, pull requests and commits are public. Never include tokens, capture files, `.env`, serial numbers, MAC
addresses or files from `.storage`. The output of `tools/tenda_probe.py` contains node names and local IP
addresses: replace them. The diagnostics download of the integration contains neither.

Report vulnerabilities as described in [SECURITY.md](SECURITY.md).

## Reports

- Something does not work: "Bug report".
- It works, or does not, with another model or firmware: "Device report". This helps even without code.

## Code

```
uv sync
uv run pytest
uv run ruff check
```

[uv](https://docs.astral.sh/uv/) downloads the matching Python version. The tests need no router. CI additionally
runs hassfest, the HACS validation and a secret scan.

- Read commands only. Write commands are not accepted.
- Router responses are untrusted: keep the limits and the cleaning
  ([hardening](docs/en/hardening_v1.1.md)).
- `custom_components/meshcanopy/drivers/` uses the standard library only and does not import Home Assistant.
- Do not copy code from projects without a license.
- Test data is made up: addresses from `192.0.2.0/24`, MAC addresses from `00:00:5E:00:53:xx`.
- Documentation in `docs/`, `examples/`, README and SECURITY exists in English and German. If you write only
  one of the two, say so in the pull request.

## Another router family

A driver implements `MeshDriver` from `drivers/base.py` and must be tested on real hardware. Please open an
issue first: the setup dialog currently knows only the Tenda Nova driver.

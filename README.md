# MeshCanopy

English | [Deutsch](README.de.md)

**Local, read-only Home Assistant integration for mesh Wi-Fi systems, currently Tenda Nova**
Version 0.4.0 (2027-01-01), [changes](CHANGELOG.md)

Reads the state of the mesh over your home network. No cloud, no write commands to the router.

- One device per mesh node: online state, number of clients (total, Wi-Fi, wired), IP address and 5 GHz
  radio reach to the neighboring nodes. Firmware as an additional sensor, disabled by default.
- Weak spots: weak Wi-Fi clients and weakest signal per node, see [find weak spots](docs/en/weak-spots_v0.4.0.md).
- Automation blueprint that reports an offline node, starter dashboard, diagnostics download without
  token, addresses and names.

![Demo dashboard with invented data](docs/images/dashboard.png)
*Demo with a simulated router and invented names.*

## Supported devices and test status

Currently only Tenda Nova is supported, tested on the MW12. Further drivers are possible if someone has the
hardware.

| What | Status |
|---|---|
| Automated tests | Home Assistant 2026.10.4 and a simulated router |
| Version 0.4.0 on a real MW12, firmware V1.0.0.44(13433) | Command line tool only (`clients`); new sensors not yet run in a real Home Assistant |
| Version 0.3.0 on a real MW12, firmware V1.0.0.44(13433) | Command line tool only (`hello`, `probe`) |
| Version 0.3.0 in a real Home Assistant (2026.12.4) with a real MW12 | Installed with HACS: setup, sensors, reconfiguration and diagnostics worked. Blueprint and long-term operation not tested |
| Version 0.1.0 in a real Home Assistant (2026.12.4) with a real MW12 | Worked |
| Other Tenda Nova models, other firmware | Unknown, [reports](https://github.com/sprobst76/MeshCanopy/issues) are welcome |

> **Not a Tenda product.** MeshCanopy is an independent project and is not affiliated with Tenda. Tenda and Nova
> are trademarks of their owners and are used here only to identify the devices. The protocol is not
> officially documented and can change with any firmware. Use at your own risk.

## Security first

The login token is a credential and crosses the LAN unencrypted. Read [SECURITY.md](SECURITY.md)
before you set this up. Tokens, captures and serial numbers do not belong in issues.

## Setup

You need Home Assistant 2026.10 or later, an **Android** phone with the Tenda app to capture the token once,
and a computer with Python 3.12 or later to extract it.

1. [Capture the login token](docs/en/token-capture_v1.2.md)
2. [Install and set up the integration](docs/en/setup_v0.3.0.md): with HACS as a custom repository or by
   hand. Also explains the values and the known limits
3. Optional: [starter dashboard and blueprint](examples/README.md)

Versions before 0.3.0 used the domain `tenda_mw12`. There is no automatic migration, see the
[changelog](CHANGELOG.md).

## Documentation

- [Architecture](docs/en/architecture_v0.3.0.md)
- [Security and threat model](SECURITY.md), [hardening](docs/en/hardening_v1.1.md)
- [Wiki](wiki/index.md): protocol, token, what Tenda documents

## Development

```
uv run pytest        # against a simulated router
uv run ruff check
```

| Path | Content |
|---|---|
| `custom_components/meshcanopy/` | Integration; `drivers/` holds the protocol without depending on Home Assistant |
| `tools/tenda_probe.py` | Diagnosis and token extraction on the command line |
| `blueprints/` | Automation blueprint |
| `examples/` | Starter dashboard |
| `docs/en/`, `docs/de/` | Guides and background, same content in both languages |
| `tests/` | Tests |

Contributions: [CONTRIBUTING.md](CONTRIBUTING.md).

## Related projects

| Project | Relation |
|---|---|
| [nedobylskiy/tenda-nova-cli](https://github.com/nedobylskiy/tenda-nova-cli) | Command line tool for Tenda Nova (MIT). Its protocol notes, derived from a Mesh5, are the basis of the Tenda driver |
| [kamiljaworski88/tenda_mw6_ha](https://github.com/kamiljaworski88/tenda_mw6_ha) | Home Assistant integration for the MW6 using a token |
| [yanvigdev/tenda_mw6_ha](https://github.com/yanvigdev/tenda_mw6_ha) | Home Assistant integration for the MW6 using a serial number login, no capture needed |

Thanks to their authors. The protocol parser in MeshCanopy is written from the public
[Protobuf specification](https://protobuf.dev/programming-guides/encoding/) and these protocol notes.

## License

MIT, see [LICENSE](LICENSE).

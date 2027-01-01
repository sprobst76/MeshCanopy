# Home Assistant integration (v1.4, 2027-01-01)

## State

- Current: `meshcanopy` 0.3.0, changes in [../CHANGELOG.md](../CHANGELOG.md).
- Per node: online, clients (total, Wi-Fi, wired), IP, 5 GHz radio reach to neighbors; firmware disabled by
  default. Polled every 60 s. At most 32 devices per entry.
- Setup, reauthentication, reconfiguration, diagnostics, blueprint for offline nodes.
- Entity ids: pattern in [../examples/README.md](../examples/README.md).

## Test coverage

- Automated tests with Home Assistant 2026.10.4 and a simulated router, including the command line tool and the
  blueprint.
- **Observed:** The command line tool of 0.3.0 (`hello`, `probe`) works with an MW12, firmware V1.0.0.44(13433).
- **Observed:** 0.1.0 worked with a real MW12 in Home Assistant 2026.12.4 and reported a failed node.
- **Observed:** 0.3.0, installed as a HACS custom repository in Home Assistant 2026.12.4 with an MW12: setup,
  sensors, firmware disabled by default, reconfiguration without entering the token, diagnostics without token,
  addresses, names and ids in the `data` part, no log entry shortly after setup.
- Radio reach entities exist only for neighbors the router reports.
- Not checked: blueprint, node failure with 0.3.0, long-term operation, influence on the Tenda app when open at
  the same time, the icon and dashboards in a browser.

## Structure

[../docs/en/architecture_v0.3.0.md](../docs/en/architecture_v0.3.0.md)

## Publication

- Repository: <https://github.com/sprobst76/MeshCanopy>, installable as a HACS custom repository.
- The HACS validation needs a description, topics and enabled issues in the settings of the GitHub repository.

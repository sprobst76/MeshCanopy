# Hardening (v1.1, 2027-01-01)

English | [Deutsch](../de/hardening_v1.1.md)

Applies to MeshCanopy 0.3.0: the integration `meshcanopy` and `tools/tenda_probe.py` (CLI). Both use the same
protocol code in `custom_components/meshcanopy/drivers/`.

## Starting point

The local protocol on TCP port 9000 is unencrypted, and the router does not identify itself to the client.
It follows that:

- Whatever answers at the configured address receives the login token in plaintext.
- Every response is untrusted input.
- The token is a credential. The protocol documentation of `tenda-nova-cli` (Mesh5) also lists write
  commands in the app's command list. Whether the token permits them is not established there and was not
  tested on the MW12. As a precaution it is treated as full access ([SECURITY.md](../../SECURITY.md)).

Attackers considered: a foreign or compromised device on the LAN, someone who can influence name
resolution, another local user on the machine holding `.env`. Anyone who controls Home Assistant or the
router itself is outside this model.

## Safeguards

| Severity | Risk | Measure |
|---|---|---|
| High | A typo or a foreign DNS answer sends the token to the internet. | Only literal IP addresses from local networks, checked right before connecting. |
| Medium | A peer trickling single bytes blocks a Home Assistant worker thread. | Deadlines for a whole response (5 s) and a whole fetch (15 s), not per read operation. |
| Medium | Responses create any number of devices in Home Assistant, at once or spread over many polls. | At most 32 nodes and 32 neighbors per node, otherwise the response is rejected. At most 32 devices per entry; further new nodes are ignored and logged. |
| Medium | Control characters in router texts manipulate the terminal or the log. | Non-printable characters are removed from name, model, firmware and IP, and the texts are limited to 64 characters. |
| Medium | Writing `.env` follows a symbolic link or destroys other entries when interrupted. | Links are refused. A new file with mode 0600 is written and atomically replaces the old one. `.env.*` is in `.gitignore`. |
| Medium | After a token change, a different mesh takes over an existing entry. | Reauthentication and reconfiguration accept only the same main node. |
| Low | A node is named like its serial number, which then appears in Home Assistant or the CLI. | Such a name is discarded. This check covers **only names**; model, firmware and IP are shown as reported. |
| Low | A malformed response counts as success. | A response without a status, with a wrong sequence number, for another command, or cut off is a protocol error. Fields of the wrong type count as missing. |
| Low | Error messages contain bytes of the response. | The messages of the driver are fixed texts, at most with the numeric status or the system's error text. This applies to the integration and the CLI. |
| Precaution | A write command is sent by mistake. | Fixed list of allowed commands (`READ_COMMANDS`) at the place that sends requests. |
| Precaution | A diagnostics file in a public issue reveals details of the network. | Allow list: driver, version, error class and, per numbered node, state, model, firmware, client counts and signals. No token, address, name, id or title. |

### Allowed addresses

`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `fc00::/7`, `fe80::/10` and loopback
(for tests and tunnels). The ranges are spelled out in the code because `is_private` in Python also covers
networks that are not LANs.

Host names are excluded on purpose: whoever controls name resolution decides where the token goes. Ideally
the main node gets a fixed address.

### Further properties

- The size of a response is limited to 64 KiB by the 16-bit length field.
- Token and serial numbers do not appear in exceptions, logs or `repr` of the node data. Forms never send a
  token back to the browser.
- The CLI takes tokens only from the environment or `.env`, never as an argument, and does not print them.

## Residual risks

1. **Eavesdropping and impersonation on the LAN.** Whoever reads the traffic or takes over the main node's
   address (ARP spoofing, new DHCP lease) obtains the token. The client cannot prevent this, because the
   protocol provides no way to verify the router.
2. **Reauthentication as bait.** A fake router can reject the token. Home Assistant then asks for a new one,
   which also ends up there. Before entering it, check that the router really is what answers at the address.
3. **Token stored in plaintext.** Home Assistant stores it unencrypted in `.storage`, so it is also in
   backups. The same applies to `.env`. A manually created `.env` should have mode 0600; the CLI does not
   check this when reading. On Windows, file modes do not provide this protection.
4. **The node id is a hash, not a secret.** Device and entity ids contain a shortened SHA-256 hash of the
   serial number without a secret key. Anyone who knows the format of the serial numbers can try candidates
   and recognize the right one. Therefore do not publish these ids; the diagnostics file does not contain them.
5. **Only the software is read-only.** The command list protects against mistakes in this project, not
   against someone who holds the token.
6. **Forged readings.** A fake router can deliver plausible values and create invented devices up to the limit
   of 32. It can also imitate the id of the main node if it knows the serial number. Security-relevant
   automations should not depend on this data.
7. **Captures.** A capture file contains the token and should be deleted after extraction.

## Verification

Automated tests cover the address check, deadlines, upper limits, text cleaning, command list, diagnostics
and writing `.env`. One test randomly alters valid responses 20,000 times (fixed seed) and checks that only
the project's own error types occur. CI also scans the repository for secrets.

```
uv run pytest
uv run ruff check
```

## Sources

- Protocol and command list: <https://github.com/nedobylskiy/tenda-nova-cli> (`PROTOCOL.md`)
- Protobuf encoding: <https://protobuf.dev/programming-guides/encoding/>
- Private address ranges: RFC 1918, RFC 4193 (IPv6 ULA), RFC 3927 and RFC 4291 (link-local)
- Python: <https://docs.python.org/3/library/ipaddress.html>,
  <https://docs.python.org/3/library/tempfile.html>
- Source code and tests of this repository

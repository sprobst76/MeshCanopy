# Security (v1.1, 2027-01-01)

English | [Deutsch](SECURITY.de.md)

Applies to MeshCanopy 0.3.0 or later: the integration `meshcanopy` and `tools/tenda_probe.py`. Safeguards and
residual risks in detail: [docs/en/hardening_v1.1.md](docs/en/hardening_v1.1.md).

## The login token is a security problem

The token consists of 32 hex characters that the Tenda app sends for the local login. The weakness is in
the router's protocol; this project can only contain it.

| Point | Status | Basis |
|---|---|---|
| Sent in plaintext over TCP 9000 | True for the Tenda app and for this integration, here with every poll (every 60 s) | `PROTOCOL.md` (Mesh5) [1], own code |
| Router identity is not proven | Whatever answers at the address receives the token | own code |
| Reusable | The same token is accepted with every poll | observed on the MW12 |
| Possibly derived from the password | Unconfirmed. 32 hex characters is the length of an MD5 hash. If the token is a hash of the password, whoever has it can guess the password offline | assumption |
| More than read access | To be assumed but not verified, see below | `PROTOCOL.md` [1] |
| Storage in Home Assistant | Unencrypted in `/config/.storage`, hence also in backups | Home Assistant storage |
| Captures | Every capture file of a login contains the token | own tool |
| Lifetime | Unknown. May change after a firmware update | README [1] |
| Revocation | Unknown. Whether changing the password, signing out of the app or a reset invalidates old tokens was not tested | – |

### What the token allows

`PROTOCOL.md` is based on captures of the **Mesh5** model and the decompiled Tenda app, not on the MW12.
Besides read commands, its command list contains write commands for parental controls (`SetTimeGrp`,
`SetUsrGrp`, `SetFmlyGrp`) and `GetMeshIdInfo` (mesh id and key). The author also states that write
commands are not part of that toolset. So it is established that the app knows such commands, **not** that
anyone has executed them with a captured token. A separate read-only permission is not documented.

Therefore treat the token like an administrator password. That this integration only reads does not protect
against others who hold the token.

## Threat model

| Attacker | Possible damage | Protection |
|---|---|---|
| Device on the LAN that listens in or takes over the router's address | Obtain the token | Only a trusted network. The software cannot prevent it |
| Wrong peer through a typo or DNS | Obtain the token | Only literal local IP addresses are allowed |
| Manipulated router responses | Block Home Assistant or flood it with devices, false values | Overall deadline, upper limits, text cleaning. False values remain possible |
| Access to a backup, `.storage`, `.env` or a capture | Read the token | Access rights, encrypted backups, deletion |

Out of scope: attackers who already control Home Assistant, the router or the Tenda cloud.

## Recommendations

1. Use a long password for the Tenda app that you use nowhere else. If the token is derived from it, a leaked
   token then endangers no other account.
2. Never forward TCP 9000 to the internet. Use a VPN for remote access.
3. Keep unknown and insecure devices off the same network. According to the app guide, the mesh offers no
   guest network in bridge mode, see [wiki/tenda-doku.md](wiki/tenda-doku.md).
4. Give the main node a fixed IP address.
5. Encrypt Home Assistant backups and do not store them unprotected.
6. Delete captures after extracting the token, also on the phone and in cloud folders.
7. Keep `.env` at mode 0600 and delete it when it is no longer needed.
8. If Home Assistant unexpectedly asks for a new token, first check that the router really is what answers at
   the address.
9. Do not base security-relevant automations on these readings.

**Token leaked?** No verified way to revoke it is known. Plausible but untested: change the Tenda password,
sign in to the app again, capture again. Then test with the **old** token
(`python3 tools/tenda_probe.py probe <IP>`): only `router rejected the login token` shows that the router
refuses it.

## Reporting a vulnerability

- On GitHub: [Security](https://github.com/sprobst76/MeshCanopy/security) tab → "Report a vulnerability", if the
  button is there.
- Otherwise open an issue **without** technical details and ask for a confidential contact.
- Helpful: version, firmware, impact, steps with made-up data.
- Never attach: tokens, captures, `.env`, serial numbers, MAC addresses, `.storage` files.

No response time is promised. Please report vulnerabilities in the router firmware to Tenda.

## Sources

1. Protocol description and README: <https://github.com/nedobylskiy/tenda-nova-cli> (accessed 2027-01-01)
2. GitHub, confidential reports:
   <https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability>
3. Own source code and observations on the MW12, firmware V1.0.0.44(13433)
4. MD5 (128 bits): RFC 1321

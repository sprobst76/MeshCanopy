# Login token (v1.3, 2027-01-01)

- 32 hex characters that the Tenda app sends for the local login. A credential, risks:
  [../SECURITY.md](../SECURITY.md).
- Obtaining it: PCAPdroid capture, guide [../docs/en/token-capture_v1.2.md](../docs/en/token-capture_v1.2.md).
- **Observed and documented:** The app sends two tokens; the first is rejected (`-1`), the second accepted.
- Storage: `.env`, `TENDA_TOKENS=a,b`, mode 600, not in Git.
- **Documented:** When signed in with a Tenda account, the token is bound to the app's cloud session.
- **Documented:** may change after a firmware update → capture again, HA then asks for reauthentication.
- **Assumption:** possibly a hash derived from the password (length of an MD5 hash).
- **Open:** origin, lifetime and revocation.
- Delete capture files after extraction.

## Commands

Python 3.12 or later and the complete repository:

```
python3 tools/tenda_probe.py extract <file>.pcap
python3 tools/tenda_probe.py probe <IP>
```

## Sources

- <https://github.com/nedobylskiy/tenda-nova-cli> (README, PROTOCOL.md)

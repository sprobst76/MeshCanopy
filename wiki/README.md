# LLM wiki: upkeep rules (v1.3, 2027-01-01)

General knowledge base about this project for LLM sessions and people. Start at [index.md](index.md).

## Public and private

| Place | Content |
|---|---|
| `wiki/` (this folder, committed) | What applies to every mesh of a supported model: protocol, Tenda documentation, integration |
| `private/wiki/` (gitignored, local only) | What concerns one specific network |

- If in doubt, private. Pages here do not link to `private/`; the reverse is allowed.
- Findings from a real device may go here only as general statements about the model and firmware, without
  measured values, topology, addresses and names.

## Layers

1. **Sources** (not rewritten): code, tests on a device, external links.
2. **Wiki**: condensed, current knowledge, one page per topic.
3. **Rules** (this file).

In case of contradiction, code and tests take precedence over the wiki.

## Rules

- Read `index.md` before working, then only the pages you need.
- New finding: update the matching page instead of appending; replace what is outdated.
- Every statement is **observed** (on an MW12), **documented** (with source) or an **assumption**, and marked as
  such.
- New page → add it to `index.md`. Every change → one line in `log.md`.
- Nowhere, not even in private: tokens, serial numbers (not even parts), public IP addresses.
- English only (the guides in `docs/` are bilingual). Version and date in the page header. File names stay
  without a version number so that links remain stable.

## Source of the pattern

- Andrej Karpathy, "LLM Wiki": <https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f>

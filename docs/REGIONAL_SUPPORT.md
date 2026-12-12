# Regional support and verification

This development fork integrates the existing P1/E1 implementation and additional regional source targets. It is intended to prepare reviewable upstream contributions, not to replace the upstream project's releases. The source requires each user's own legally dumped discs. Original game data, extracted executables, translated guest code, compiled game libraries and private save files are not distributed.

## Compatibility and test provenance

| Target | Game ID | Header revision | Native development evidence before consolidation | Maintainer Linux hardware report (2026-12-12) |
| --- | --- | ---: | --- | --- |
| P1 | SMNP01 | 1 | Existing upstream implementation | Full game, pass |
| E1 | SMNE01 | 1 | Existing upstream implementation | Full game, pass |
| E2 | SMNE01 | 2 | v2/v3 builds, isolated native gameplay, save/reload | Full game, pass |
| J1 | SMNJ01 | 1 | v3 native RVZ import, World 1-1 movement/jump, save/reload, cached import | Full game, pass |
| J2 | SMNJ01 | 2 | v3 native World 1-1 movement/jump, save/reload | Full game, pass |
| P2 | SMNP01 | 2 | v3 native World 1-1 movement/jump, save creation/update | Full game, pass |
| K | SMNK01 | 0 | v3 native World 1-1 movement/jump, save creation/update | Full game, pass |
| W | SMNW01 | 0 | v3 native World 1-1 movement/jump, save/reload | Full game, pass |

The fork maintainer reports completing every revision 100% on a Linux device, with all minigames, multiplayer, working saves, correct audio and graphics, and smooth gameplay. This report covers all eight rows, not just the newly added targets. Exact hardware specifications, ISA used for each revision and instrumented performance measurements were not supplied. These are maintainer-reported results, not an independently reproduced eight-revision full-game test suite.

Independent development smoke tests used software Vulkan and muted/dummy audio for the newer regional targets. The J1 smoke test used the actual RVZ image and tested a fresh launch, original Japanese text, gameplay, normal exit, reload into the world map and cache reuse without the extractor. It did not independently test full completion, minigames, multiplayer or hardware audio. The source includes reproducible disc-backed audits in `projects/nsmbw/tools/` and synthetic mapping/launcher regression tests.

## Input and build scope

- Local native Linux x86-64 builds: [instructions and reference disc requirements](BUILDING.md#regional-linux-source-builds).
- Disc images: ISO, WBFS, RVZ, or extracted DATA folder. Extract outer ZIP/7z containers first. The pinned nodtool handles direct image import and the launcher caches the result. The standalone regional driver checks exact revision and extractor checksum.
- The P1 reference map and bounded regional corrections are derived from original relocation evidence; an address-map match is not proof that every function is semantically equivalent. The audit tools report unresolved or changed mapping sites rather than silently treating them as equivalent. Earlier P1/P2/K/W image extraction audits retained a disc asset-integrity warning; J1 passed the full data-partition hash validation.
- Windows execution, all ISA variants, controller combinations, performance comparisons, AppImage distribution and Steam Deck support are not certified by the current hardware report. Some additional native options/menu text retains English fallback. Experimental local-build markers and public packaging safeguards are unchanged pending review.
- The project does not claim support for unlisted revisions or the China release.

## Save data

Native Linux uses `$XDG_DATA_HOME/WiiCompiled`, defaulting to `~/.local/share/WiiCompiled`. Windows uses `%LOCALAPPDATA%/WiiCompiled`. Under `NAND/title/00010004/`, the original region-specific title identities are:

| Region | Directory |
| --- | --- |
| PAL (P1/P2) | `534d4e50` |
| USA (E1/E2) | `534d4e45` |
| Japan (J1/J2) | `534d4e4a` |
| Korea (K) | `534d4e4b` |
| Asia / Taiwan (W) | `534d4e57` |

Each directory contains `wiimj2d.sav`. Revisions in the same region intentionally share their original title ID. Back up existing saves before switching revisions or use an isolated `XDG_DATA_HOME` during development. No cross-region conversion or universal save compatibility is claimed.

## Regional mapping and runtime notes

- E2: see [E2 mapping verification](E2_SUPPORT.md#mapping-verification).
- J1 and J2: independently bounded bases BSS corrections; separate revision tables and identical regional save identity.
- P2: separate mapping and audited REL layout; no P1 library fallback.
- K and W: audited relocation-based BSS corrections, region-specific scene sentinel/profile IDs and GX pointer mapping; inherited incompatible legacy IPC override is excluded where verified. W maps through P2 and K. Native local-build gates remain in place.
- Reproduce the original-disc audits with the `audit_*_code.py`, `audit_reference_revisions.py`, `audit_k_*`, and `audit_w_runtime.py` tools. Use only your own extracted code and a verified community map. The tests do not require game data.

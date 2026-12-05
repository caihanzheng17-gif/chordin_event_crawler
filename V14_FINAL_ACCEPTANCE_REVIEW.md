# Chordins V1.4 Final Acceptance Review

Date: 2026-10-12  
Status: **ACCEPTED / FROZEN**  
Approval: Explicit user approval received on 2026-10-12 ("披准", interpreted as "批准").

## Scope

Final review of V1.4 city/source work, including Guangzhou B2 and Shenzhen B3:

- SZYHT (Shenzhen Concert Hall) ticket-status false-positive fix
- SZSO (Shenzhen Symphony Orchestra) adapter and live behavior
- Cross-source dedup evidence
- Full test suite and V13 Frozen Core integrity

No Frozen Core file was changed. The project directory has no Git metadata, so this record does not claim a commit-based change audit.

## Independent reviews

### SZYHT — PASS_WITH_CONCERNS (Qwen)

- The real Khatia fixture retains the conditional pre-sale notice and now parses as `UNKNOWN`, not `SOLD_OUT`.
- Explicit `ticket-status` sold-out markup still parses as `SOLD_OUT`; this is demonstrated by an independent synthetic fixture, not a real captured sold-out page.
- A buy button alone and neutral/ambiguous status evidence remain `UNKNOWN`; `ON_SALE` is not inferred.
- Adapter tests: 14 passed. Full suite: 853 passed.
- Live smoke: 32 records; all 32 Shenzhen / Shenzhen Concert Hall; 0 exceptions; ticket status `UNKNOWN=32`; discovery `PARTIAL`.
- Cross-source positive and negative dedup cases are backed by real fixtures.

Concern: current live pages provide no structured sold-out status to corroborate the sold-out branch. This is non-blocking; the parser is conservative and the explicit branch has fixture coverage.

### SZSO — PASS_WITH_CONCERNS (DP)

- Date parsing, venue/hall, program, multi-session splitting, past filtering, and undated-event handling passed independent review.
- SZSO adapter tests: 51 passed, 0 failed, 0 skipped, 0 errors.
- Live smoke on 2026-10-12: `RAW_COUNT=117`, `CONFIRMED_UPCOMING=6`, `NEEDS_CHECK_UNDATED=6`, `PAST_FILTERED=107`, `EXCEPTION_COUNT=0`, `DISCOVERY_STATUS=PARTIAL`.
- The 2027-01-09 Rakhlin event remains three distinct sessions. No past event entered confirmed-upcoming, and no undated event was assigned a future date.
- Cross-source positive and negative cases use the frozen dedup engine and real source fixtures.

Concern: live discovery is partial and can vary as dates pass and the source archive changes.

## Test-count reconciliation

- Current collected count: **853**.
- Current full-suite result: **853 passed / 0 failed / 0 skipped / 0 errors**.
- The 2026-10-11 baseline audit recorded 852 passing tests. The current count is one higher.
- Earlier reports recorded 861 and 877 at earlier stages. Those totals are not the current tree's baseline. The available pytest cache contains accumulated/renamed node IDs and is not a reliable one-to-one historical inventory; with no Git history or archived test snapshot, an exact test-by-test reconciliation from 877 is unavailable.
- No evidence of a recent unexplained mass deletion was found. The current 853-test result is the reproducible acceptance baseline.

## Frozen Core integrity

All seven SHA256 values match `V13_FREEZE_MANIFEST.md`:

| File | SHA256 |
|---|---|
| `models/event.py` | `3bed8d32c7b374e62647904f606379812c3daee70ea128345701b0a78f4b7da3` |
| `pipeline/dedup.py` | `2b8229738e51574f93f20509f262a06f862157b37b6352c86f84757051377187` |
| `pipeline/identity.py` | `8eee5de12a0303a8e12163a4324ad0a644124e8773f7aaac147e9d348cdc2c20` |
| `pipeline/event_diff.py` | `9bd591239697ca3a8045faf923ea52c5d957adfcdb049fb97921a0239b1f280c` |
| `pipeline/event_lifecycle.py` | `a80e6f15fa7e950c52f6f05104714195d8967ebec056261f7d5b2fc97ef6035e` |
| `pipeline/quality_flags.py` | `1a8fe124b2ed43b805ad3b64505d8d7b56348acdc28fedd88f6bca331a291d3c` |
| `pipeline/validate.py` | `a9c77b1eaa5bd501c7d72100ad2a21d06085dfda6f81b2dac373b753c8b1d377` |

## Remaining concerns

1. SZYHT sold-out parsing has synthetic explicit-status coverage but no live sold-out page corroboration; current live pages correctly remain `UNKNOWN`.
2. The project has no Git metadata. The current 853-test baseline is verified, but the earlier 877 total cannot be reconstructed as an exact historical node-ID diff.
3. SZYHT and SZSO discovery are `PARTIAL`, accurately reflecting their source coverage.

These are documented, non-blocking limitations. No failing test, Frozen Core mismatch, or unresolved adapter blocker remains in the supplied review evidence.

## Final decision

**V1.4 is ACCEPTED and FROZEN** using the 853-test current baseline and the V13 Frozen Core manifest. The documented non-blocking concerns remain part of the accepted record. Frozen Core hashes remain the V13 manifest values; this approval does not alter those files or hashes.

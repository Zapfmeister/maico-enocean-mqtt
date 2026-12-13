# Plan: poll sends the desired state (#42, Phase 1)

## Why

Phase 0 (issue #42, note 159122) showed:

- The MAICO unit accepts the second of two telegrams sent close together (10 of 10 runs, down to 7 ms). No per-unit minimum interval is needed.
- `_handle_status_report` replaces `_states[name]` with the reported state, and `_poll_loop` rebuilds a full set-level telegram from `_states` every `poll_interval`. Once a unit reports the wrong mode (a lost telegram, for example), the bridge re-sends that wrong mode every 10 s. On 2026-12-13 this kept the Bad unit in summer mode for 46 minutes.

Fix the cause: keep what the bridge wants (desired) apart from what the unit reports (reported), and let the poll send the desired state.

## Design

**Data model.** `DeviceStore` (holds `states`, `status`, ...) gets a third per-device dict, `desired: dict[str, VentilationState]`. It has one writer: the command path (`set_level`, `set_mode`). `states` stays the reported/published state, and `_handle_status_report` remains its only writer for device-originated changes.

**Writers of `desired`:**
- `set_level` and `set_mode`, at the point where they send a telegram. They store exactly the (level, mode) they sent, with BOOST and SLEEP kept as the logical mode (same values they put into `_states` today).
- Deferred commands (`source == "ha"` during a boost or sleep timer) do not touch `desired`. The running boost or sleep stays desired, as today.
- Timer restore, RLS apply and auto-discover already go through `set_level` and `set_mode`, so they need no own code.

**Readers of `desired`:**
- `_poll_loop`: if `name in desired`, build the telegram from `desired[name]`, with the same mapping as today (BOOST becomes SUMMER, other non-HE/SUMMER modes become HEAT_EXCHANGER, level as stored). If `name not in desired`, behave exactly as today (probe before the first report, after that the reported state). The bridge then adopts the state of a unit it has never commanded, as it does today.
- `set_level` derives the mode to send from `desired[name]` first, then from `_states` (today it uses `_states`). Otherwise a level command right after a wrong report would carry the wrong mode again.
- `set_mode` (normal branch) derives the level from `desired[name]` first, then from `_states`.
- `set_mode` BOOST and SLEEP: the saved pre-timer state is taken from `desired` first, then from `_states`.

**Reported state handling.** `_handle_status_report` keeps overwriting `_states` and publishing it, so HA shows the device truth. If `desired[name]` exists and the effective (mode, level) differ from the report, it logs one WARNING on the transition into the mismatch (not on every report) and one INFO when it matches again. Comparison uses the poll mapping (BOOST is compared as SUMMER with level 5, SLEEP as level 0).

**Lifecycle.** `desired` entries are removed or renamed wherever `states` entries are today (`web.py:570`, `:733`, `:768`). No persistence across restarts: after a restart the bridge starts with an empty `desired` and adopts the reported state, as today.

**Slaves.** They are never addressed directly (`_resolve_to_master`), so they get no `desired` entry.

## Out of scope

- An async send worker, a per-unit minimum interval, or collapsing commands. Phase 0 shows they are not needed. The RLS stagger (`RLS_SYNC_STAGGER`) stays untouched.
- Verify and retry with an attempt cap: tracked in a follow-up issue.

## Open decision

The klaerung block on #42 (note 159123) asks whether the poll should always send the desired state (default `desired`). This plan implements the default. With option `desired-capped`, only the poll reader changes, and the data model stays the same.

## Tests (pytest, modelled on `tests/test_rls_stagger.py` and `tests/fakes.py`)

1. Regression for the incident: `set_level(Bad, 2)` while the desired mode is summer, then `set_mode(Bad, HEAT_EXCHANGER)`, then a status report with summer and level 2. The next poll must send `0xE2` (HE, L2), not `0xEA`.
2. `set_level` after a wrong report keeps the desired mode.
3. A never-commanded device: the poll follows the reported state (unchanged behavior).
4. Boost: the poll sends summer at level 5 while desired is BOOST. After the timer restore, the poll sends the restored mode.
5. A deferred `ha` command during boost does not change what the poll sends.
6. The mismatch WARNING is logged once per transition, not on every report.
7. Device rename and remove in the web layer carry `desired` along or drop it.

Run the full suite in the pinned Python container. Bump the version via `scripts/bump-version.py` (patch).

## Additions after plan-check (approved by GZ, 2026-12-13: option `desired` + RLS yield)

1. **RLS compares against desired.** `_rls_apply` and `_rls_sync_all` decide whether to call `set_mode` by comparing the RLS mode with the desired mode (fallback: reported). Test: desired HE, reported summer, RLS summer → a summer telegram goes out.
2. **RLS yield.** When an RLS command arrives and `rls_global_sync` is off, the bridge clears all `desired` entries, so the poll adopts the reports again (the RLS may be paired with units directly). Test.
3. **Slaves.** The poll never uses a `desired` entry of a device whose current role is slave. It falls back to the mirrored reported state, as today. A `desired` entry is dropped when a device becomes slave. Test.
4. **Copy, not alias.** `desired` stores its own `VentilationState` copies. `_handle_sync` and the slave mirror never touch them. Test: set level, feed a sync telegram with another level, check the poll target.
5. **Poll seam.** Extract the telegram choice of `_poll_loop` into `_poll_target(name) -> tuple[int, VentilationMode]`. Tests assert on it and on the bytes sent through the fake serial.
6. **Second boost/sleep.** While a timer runs, `set_mode` BOOST/SLEEP keeps the existing saved pre-timer state. Test: boost, boost again, timer expires → the original mode and level return.
7. **`set_power`** reads the level from `desired` first.
8. **Lifecycle.** Web remove and rename handle `desired` like `states`.
9. **Mismatch mapping.** SLEEP_HEAT and SLEEP_SUMMER compare as level 0 with the mode the unit reports for sleep. The warning is only for HE/SUMMER and level differences.

Out of scope, follow-up issues: the probe poll after a restart sets every unit to HE level 2, and `_pending_after_timer` is not cleared when a manual command cancels a timer.

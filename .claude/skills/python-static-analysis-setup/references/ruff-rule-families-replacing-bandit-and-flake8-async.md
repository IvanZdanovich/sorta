# Ruff rule families that replace bandit and flake8-async

RUFF_FAMILY_ADDED_ONE_BY_ONE_NEVER_ALL — Curated families keep noise low.
Wrong: select `ALL` with preview. The seeded app got 55 false alarms for the same 17 hits, and a 200,000-line service got 31,243 findings. An upgrade can also turn CI red with no code change.
Check: no ruff config selects `ALL`.
Why: `ALL` with preview gave the seeded app 55 false alarms for the same 17 hits, and a 200,000-line service 31,243 findings.

DEPENDS_AS_ANNOTATED_BY_FAST002_FIX — Run `ruff check --select FAST002 --fix` once, to get `Annotated[T, Depends(f)]`.
Wrong: ignore `B008` instead. The old pattern stays legal, so it spreads.
Check: no endpoint has `= Depends(f)` as a default.

BANDIT_AND_FLAKE8_ASYNC_REMOVED_WHEN_RUFF_S_ASYNC_ON — You lose only bandit's few checks that ruff has not ported.
Wrong: keep both. You get noise.
Check: neither bandit nor flake8-async runs where ruff `S` and `ASYNC` are selected.
Why: ruff `S` caught the same 8 seeded defects as bandit 1.9.4. On the large service, 82% of bandit's 346 findings were `assert` statements. flake8-async added 24 false alarms from `ASYNC910`.

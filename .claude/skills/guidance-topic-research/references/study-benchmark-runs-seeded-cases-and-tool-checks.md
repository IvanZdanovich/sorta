# Study benchmark runs, seeded cases, and tool checks

ADVICE_CLAIM_MEASURED_WHEN_NO_INDEPENDENT_NUMBER — Seed known cases into a small fixture, run every option on it, and score with a script.
Wrong: trust documentation alone. It can be wrong.
Check: each such claim has a script and an output.
Why: documentation said a rule covered a blocking call, but the fixture showed it missed the chained form.

ONE_BENCHMARKED_PAIR_PER_STUDY — Decide the other choices from documentation and published data.
Wrong: take a timing that decides no entry. The conversion drops it as background.
Check: at most two options were timed.

SEEDED_CASE_MARKED_WITH_COMMENT_ID_ON_ITS_LINE — The scoring script maps each reported line to a mark such as `# D07`, and counts the rest as noise.
Wrong: score by hand. Results change between runs and cannot be repeated after a tool upgrade.
Check: every seeded case has its mark.

TOOL_RUN_SHOWS_NON_ZERO_FILE_OR_CASE_COUNT — Read the count before you trust the result.
Wrong: read that as clean. It looks like a tool with no false alarms.
Check: every tool run in the notes shows a non-zero file or case count.
Why: a scanner that skipped ignored folders printed "Scanning 0 files" and exited 0.

DETECTION_RUN_ONCE_TIMING_MEDIAN_OF_3_AFTER_WARMUP — Time only the options that decide a choice, and tag a one-run result `[RR-1run]`.
Wrong: time once. Cache warm-up mixes into the number.
Check: each timing has three runs after a warm-up.
Why: a type checker's first run took 25 seconds, later runs under one.

MEASUREMENT_HAS_HARDWARE_OS_TOOL_VERSIONS — Write one environment block in the notes.
Wrong: record the number alone. The next upgrade makes it look wrong for no visible reason.
Check: every measurement points to that block.

LARGE_REAL_CODEBASE_ONLY_WHEN_FINALISTS_TIE_ON_FIXTURE — Do it when the choice also depends on scale; a clear fixture result needs no clone.
Wrong: always clone a large project. It costs hours and rarely changes a clear result.
Check: a clone exists only for a tie.
Why: on a 200,000-line service, one type checker reported 503 errors where the current checker reported none.

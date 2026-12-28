# Study notes folder and final report checks

LAST_RAW_OUTPUT_SCRIPT_FIXTURE_KEPT_IN_NOTES — Keep a cloned codebase as its commit hash.
Wrong: no file supports a number in the report. It cannot be checked or rerun.
Check: every measured number in the report points to a script and a saved table or raw output file in the notes.

NO_NODE_MODULES_VENV_BUILD_OR_CLONE_IN_NOTES — Record the lockfile and commit hash; pushed files stay in the research branch's history.
Wrong: leave installs in the notes folder. They get pushed.
Check: the notes folder holds no `node_modules`, virtual environment, build output or clone.
Why: one push carried about 12,800 `node_modules` files.

RESULT_TABLE_SAVED_AS_CSV_OR_JSON — Quote report numbers from those files, so that a script can compare the two.
Wrong: type numbers from the terminal into the report. One changes on the way, and nobody sees it.
Check: each table in the report has its file.

REPORT_LISTS_EVERY_UNMEASURED_QUESTION — A named gap warns the unit's writer not to give firm advice there.
Wrong: leave a gap unnamed. It reads as covered, and the unit turns it into confident advice.
Check: the report holds a list of what was not measured.

REPORT_NUMBERS_COMPARED_WITH_TABLES_BY_SCRIPT — The script lists each number it cannot find; do this before you hand the report over.
Wrong: copy numbers by hand without a check. They change on the way: in one report, two counts differed from their raw output.
Check: the number-check script lists no number that differs from its saved table.
Why: in one report, two counts differed from their raw output.

FINDINGS_ONCE_AS_UP_TO_30_ITEMS — Use a short form for Items that decide nothing.
Wrong: also ask for principles and recommendations. They restate the Items, and the conversion reads only the Items.
Check: the report states its findings once, as Items, and holds no second list of principles.

STUDY_TITLE_EFFECTIVE_TOPIC_NAMES_NOTES_AND_REPORT — Use `research_notes/Effective <Topic>/` and `reports/Effective <Topic>.md`.
Wrong: name the folder and the report differently. Nobody finds the notes behind a report.
Check: both paths hold the same title.

NOTES_OPEN_WITH_FILE_LIST_ENVIRONMENT_VERSIONS — A reader rechecking a number starts from that list.
Wrong: open with the first finding. A reader must search the folder to learn what a number came from.
Check: the list names every file in the folder.

REPORT_ENDS_WITH_ITEMS_AND_DELIVERABLES — The unit is written from the Items, so they come after the evidence they rest on.
Wrong: put the Items first. They then cite evidence that the reader has not seen.
Check: the Items cite the sections above them.

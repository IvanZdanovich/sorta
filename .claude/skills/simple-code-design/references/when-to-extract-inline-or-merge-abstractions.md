# When to extract, inline, or merge abstractions

INLINE_UNTIL_SECOND_REAL_CASE — Every reader has to follow each layer of code.
Wrong: add an interface with one implementation, or a registry with one entry. You ship flexibility nobody uses.
Check: no interface has one implementation, and no registry one entry.

HELPER_EXTRACTED_AT_THIRD_REAL_USE — Extract one stable shape, and leave the copy standing at two.
Wrong: merge it early. It joins callers that later change for different reasons.
Check: each newly extracted helper has three real uses, or holds one fact that was stated twice.

REPEATED_FACT_RULE_CONSTANT_UNIFIED_AT_TWO — The test: one copy must always change when the other does, for the same reason.
Wrong: leave them apart. One copy is updated and the other is forgotten.
Check: no fact is stated in two places.

FUNCTION_WITH_ONE_CALLERS_FLAG_INLINED_BACK — Then delete the branches each caller does not use.
Wrong: leave it shared. Every caller pays to read the conditions of the others.
Check: no shared function has a mode parameter for one caller.

FORWARDING_LAYER_MERGED — A layer earns its name only by knowing something the next one does not.
Wrong: keep a forwarding layer. Readers learn a name with nothing behind it.
Check: no layer only forwards calls.

MOVED_OR_MERGED_CODE_KEEPS_ITS_CHECKS_AND_ERROR_HANDLING — List the input checks, error branches, and cleanup of each old version first.
Wrong: keep the shorter of two near-copies. The other one closed the file on failure, and now nothing does.
Check: each check, error branch, and cleanup of the old code is in the new code, or its removal has a reason.

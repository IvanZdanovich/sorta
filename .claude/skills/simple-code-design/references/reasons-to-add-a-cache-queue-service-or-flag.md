# Reasons to add a cache, queue, service, or flag

BETTER_SHAPE_TAKEN_WHEN_IT_COSTS_NO_CODE — Use a keyed lookup for a list scan, or a query with a row limit.
Wrong: pass these up. That is not restraint, because nothing was saved.
Check: no list scan stands where a lookup has the same length.

SPEED_WORK_ONLY_ON_MEASURED_MISSED_TARGET — The measurement names the one part that dominates.
Wrong: tune from a guess. You add code to a part that was never slow.
Check: each speed change names a missed target and a measurement, and each cache has a limit, an expiry, and a tested off path.

CALL_CUT_QUERY_FIXED_BIGGER_MACHINE_THEN_CACHE — The early steps make the code both faster and smaller.
Wrong: add a cache or a queue first. You add a second copy of the truth that can disagree with the first.
Check: each cache says why the earlier steps were not enough.

CACHE_HAS_SIZE_LIMIT_EXPIRY_AND_TESTED_OFF_PATH — Test the system with the cache empty and with it off.
Wrong: skip that path. The system quietly comes to need the cache, and an empty cache becomes an outage.
Check: both tests exist.

MOVING_PART_NAMES_REASON_OWNER_REMOVAL_PATH — This covers each new cache, queue, service, flag, or option.
Wrong: add it without a reason. It stays after the reason is gone.
Check: each new cache, queue, service, flag, option, or dependency names its present reason, owner, and removal path.

RELEASE_FLAG_OWNER_REMOVAL_DATE_FRESH_NAME — An old flag keeps dead code reachable.
Wrong: reuse its name. You can switch that old code on in production.
Check: each flag has all three.

OPTION_NEVER_CHANGED_BECOMES_CONSTANT — Most users keep the default; `TUNING_SETTING_FOR_CLOCK_SKEW_SENSOR_HARDWARE_TIMING` names the exception.
Wrong: keep such an option. It doubles the states to test.
Check: each option has a value set somewhere.

TUNING_SETTING_FOR_CLOCK_SKEW_SENSOR_HARDWARE_TIMING — On physical hardware, such a constant was never constant.
Wrong: hard-code it. The short version breaks when it meets that hardware.
Check: each hardware timing value can be set.

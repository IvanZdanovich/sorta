# File upload size, name, and image metadata tests

UPLOAD_ONE_BYTE_OVER_CAP_GETS_413 — Cap the size in the handler.
Wrong: skip that test. Someone can remove the cap and no test fails.
Check: a test sends that file.

UPLOAD_STORED_BY_BASE_NAME_ONLY — The base name holds no folder parts.
Wrong: keep the full name. A client filename with `../` becomes part of the stored path. Only a test that sent that name caught it.
Check: a test sends a name with `../`.

IMAGE_REENCODED_WITHOUT_GPS_BEFORE_OTHERS_FETCH — Phone photos carry the GPS position; Sharp 0.35 drops it by default.
Wrong: call `withMetadata()`, `keepMetadata()`, or `keepExif()`. The position stays in the file.
Check: a test uploads a photo with a GPS tag and finds none in the stored file.
Why: Sharp's prebuilt binary cannot decode HEIC, so convert HEIC elsewhere or refuse it.

UPLOAD_SERVED_ONLY_AFTER_NO_THREATS_FOUND — Refuse the file while the scan is pending or failed.
Wrong: serve any other result. `UNSUPPORTED`, `ACCESS_DENIED`, and `FAILED` files were never checked.
Check: a test finds an upload refused to other users until its scan result is clean.
Why: GuardDuty for S3 sets the `GuardDutyMalwareScanStatus` tag only if tagging was on before the upload. This was read from the AWS documentation, not tested.

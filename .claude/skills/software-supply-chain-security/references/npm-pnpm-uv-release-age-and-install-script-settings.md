# npm, pnpm, and uv: release age and install scripts

THREE_DAY_RELEASE_AGE_DELAY — This is a measured default, not a hard limit.
Wrong: set one day to get features sooner. That lets through about one hijacked version in ten.
Check: the configured delay is three days or more.
Why: in npm malware advisories of 2024–2026, hijacked versions of packages with 10,000 or more monthly downloads were reported a median 4.8 hours after publish. A 1-day delay would have kept out 90% of them, 3 days 95%, and 7 days 97%.

URGENT_FIX_EXEMPTED_BY_PACKAGE_NAME_ONLY — Use pnpm `minimumReleaseAgeExclude`, npm `min-release-age-exclude`, or uv `exclude-newer-package`, and remove the entry later.
Wrong: lower the delay for all packages. Every other fresh release then comes in too.
Check: the delay itself is unchanged.
Why: Dependabot already skips its cooldown for security updates.

INSTALL_SCRIPT_APPROVED_BY_PACKAGE_NAME_THEN_APP_RUN — Use `npm install-scripts approve <pkg>` then `npm rebuild`, or `pnpm approve-builds`.
Wrong: skip the check. A needed script can stay blocked while npm 12 still exits 0, so the failure shows only at run time.
Check: the app ran after the rebuild.

NPM_PNPM_UV_CONFIG_BLOCKED_SCRIPTS_THREE_DAYS — Write one file per package manager in use, as below.
Wrong: configure npm only in a repo that also uses uv. The Python side installs whatever came out today.
Check: each file holds the values shown.
Why: the values were tested against npm 11.19.1 and 12.2.1, pnpm 12.14.0, and uv 0.12.1.

```ini
# .npmrc (npm 11.10 or later)
ignore-scripts=true
min-release-age=3
```

```yaml
# pnpm-workspace.yaml
minimumReleaseAge: 4320
allowBuilds: {}
```

```toml
# pyproject.toml
[tool.uv]
exclude-newer = "3 days"
```

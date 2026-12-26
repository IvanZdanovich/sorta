---
name: software-supply-chain-security
description: Use when adding, upgrading, or removing a Python or JavaScript dependency, changing a lockfile or package manager config, setting up dependency, malware, or secret scanning in CI, or responding to a malicious package. Not for app secrets; use secrets-management.
---

# Intent

Produce dependency and CI changes where every package is real, locked, old enough, and scanned, every install runs no unapproved script, and every scanner fails the build on what it finds.
When entries conflict or none applies, choose the package manager's own control over a scanner, and a check that fails the build over one that only reports.

# Steps

FLOW: VET → ADD → SCAN → REPORT ↺ VET

VET — Vet each new or upgraded package for existence, repository, age against the delay, downloads, and install scripts.
Done when each package has a registry record that matches the intended project and a version older than the delay. Use `npm view <pkg> time.created repository.url scripts` or the PyPI JSON API.

ADD — Add each package with the package manager command, so manifest and lockfile change together.
Done when the lockfile holds the new version and the install ran frozen with scripts blocked. A hand-edited manifest leaves the lockfile behind.

SCAN — Scan the changed lockfiles with osv-scanner, and fix, replace, or record an ignore with expiry for each finding on a changed package.
Done when no unexplained finding remains on a changed package and no MAL id appears. Return to VET when a replacement package is needed.

REPORT — Report each added package with why it is needed, its version age, any approved script, and any recorded ignore.
Done when a reviewer can see every new package and every loosened check in the change description. Without it, an approval or an ignore slips in unseen.

# Reasoning Principles

CHECK_PACKAGE_EXISTS — Check that a package exists, links to the intended repository, and has real age and downloads before adding it.
Code models invent package names: at least 5.2% of packages in commercial models' code and 21.7% in open models' code did not exist. If you add one unchecked, an attacker may have registered that name. The guarddog verify mode skipped removed typosquats without a word. The cost is one registry lookup per new package.

PICK_VERSION_OLDER_THAN_DELAY — Pick a version older than the project's release-age delay, never one published today.
Hijacked releases of axios, chalk, and debug were live for one to four hours. If you pin an exact new version, the delay may not stop it. The default 24-hour delay of pnpm 12.14.0 applies to ranges, but it installed a two-hour-old exact pin. The cost is waiting days for new features.

USE_REGISTRY_VERSION_SPEC — Use a registry version range for every dependency, rather than `latest`, a git URL, a tarball, or `file:`.
No scanner studied reported these specs, and guarddog could not inspect them. If you use a git or `latest` spec, what installs changes with no lockfile change to review. The cost is publishing a fork before depending on it.

WRITE_RELEASE_AGE_EXPLICITLY — Write the release-age delay in the package manager's own config file.
npm and uv have no default delay, and once pnpm's setting was written down, the fresh exact pin failed. If you rely on pnpm's default, it is not strict. Older npm versions ignore `min-release-age` silently, so require npm 11.10 or later. The cost is a config line per package manager.

SET_THREE_DAY_DELAY — Set the delay to three days for version updates.
In npm malware advisories of 2024–2026, hijacked versions of packages with 10,000 or more monthly downloads were reported a median 4.8 hours after publish. A 1-day delay would have kept out 90% of them, 3 days 95%, and 7 days 97%. This is a measured default, not a hard limit. The cost is three days before a new release reaches the project.

EXEMPT_URGENT_FIX_BY_NAME — Exempt one named package from the delay when its security fix is newer than the delay, rather than lowering the delay for all.
pnpm `minimumReleaseAgeExclude`, npm `min-release-age-exclude`, and uv `exclude-newer-package` take a package name. Dependabot already skips its cooldown for security updates. The cost is an entry to remove after the delay passes.

BLOCK_INSTALL_SCRIPTS — Block dependency install scripts by default.
npm 12 blocks scripts, pnpm 12 fails the install, and npm 11 needs `ignore-scripts=true` in `.npmrc`. If you keep npm 11 defaults, which every current Node release bundles, scripts run. The s1ngularity postinstall used installed agent CLIs with permission-bypass flags to sweep secrets. The cost is approving each native package by hand.

APPROVE_SCRIPTS_BY_NAME — Approve a dependency's install script by package name, then rebuild and run the app.
Use `npm install-scripts approve <pkg>` then `npm rebuild`, or `pnpm approve-builds`. If you skip the check, a needed script can stay blocked while npm 12 still exits 0, so the failure shows only at run time. The cost is one approval per package that compiles.

SCAN_LOCKFILES_WITH_OSV — Scan every lockfile with `osv-scanner scan source -r .`.
On a seeded repo with uv, pip, and npm files, it found 13 of 13 vulnerable or malicious packages. Only it labelled malware with MAL ids. If you use npm audit or pip-audit instead, they find 6 and 5, each in its own ecosystem only. The cost is 2 to 3 seconds and a call to the OSV API.

KEEP_DEV_DEPS_IN_SCAN — Keep dev dependencies in every vulnerability scan.
The fixture's only advisories in the CISA known-exploited list or with a high exploit score were in vite 5.0.0, a dev dependency. If you keep the defaults, trivy, grype, and `npm audit --omit=dev` drop dev dependencies; with trivy, use `trivy fs --include-dev-deps`. The cost is more findings to triage.

MAKE_SCANNERS_FAIL_STEP — Make every scanner step fail on findings, and prove it once with a known bad package or secret.
Pass `--exit-code 1`, `--fail-on high`, `--fail`, use `detect-secrets-hook`, or pass `--exit-non-zero-on-finding`. If you keep the defaults, trivy, grype, trufflehog, detect-secrets `scan`, and guarddog exit 0 with findings, so a green step can hide them. The cost is nothing.

TREAT_MALWARE_AS_INCIDENT — Treat a malicious-package finding as an incident: remove the package and rotate every secret the install could read.
A malicious version runs code at install, so the machine and CI runner that installed it are exposed. If you skip the advisory id, you can miss it: trivy and grype show malware like an ordinary advisory. The cost is rotation work after each hit.

BLOCK_ON_CHANGED_DEPENDENCIES — Block a pull request on new fixable advisories in the dependencies it adds or changes, and report the rest from a nightly scan.
Advisories for unchanged dependencies arrive from the database, not from the change. If you block on them, unrelated work stalls until someone disables the gate. The cost is a nightly job that someone must read.

ORDER_FIXES_BY_KEV_EPSS — Order fixes by the CISA known-exploited list and the EPSS exploit score, never using them to ignore a finding.
Library flaws rarely enter the list. If you gate on these scores, you may block nothing. On a large real monorepo, 0 of 77 CVEs were in the list or scored 0.01 or more. The cost is fixing more than a list-only policy would.

RECORD_IGNORE_WITH_EXPIRY — Record every ignored advisory with its id, a reason, and an expiry date.
osv-scanner reads `[[IgnoredVulns]]` with `id`, `ignoreUntil`, and `reason` from `osv-scanner.toml`, and it removed only the named advisory. If you write an ignore with no expiry, it hides later advisories for the same package. The cost is renewing ignores that still apply.

SCAN_STAGED_SECRETS — Scan staged changes for secrets before each commit with `gitleaks git --pre-commit --staged`.
It exited 1 on a staged key and 0 on a clean change, in under 0.1 second. A secret that never leaves the machine needs no rotation. If you rely on GitHub push protection instead, any writer can bypass it. The cost is a pre-commit hook.

BASELINE_HISTORY_BEFORE_GATING — Baseline the existing history's secret findings before a secret scan blocks merges.
On a large real repo, gitleaks reported 112 findings in history, and 10 of 10 sampled generic hits were test values or placeholders. If you turn a gate on without a baseline, it gets disabled. Pass the reviewed baseline with `--baseline-path`. The cost is reviewing the baseline once and rotating anything real in it.

PREFER_GITLEAKS_FOR_SECRETS — Prefer gitleaks as the blocking secret scanner, with detect-secrets only for repos that keep config secrets.
On the seeded repo gitleaks found 11 of 13 secrets with no false alarm, trufflehog 10 or 11, and trivy 6. If you block with detect-secrets, which alone found a plain password literal, you get noise: 3 decoys hit and 1,111 findings on the real repo. The cost is missing some generic secrets that review must catch.

KEEP_TEST_SECRETS_FAKE — Keep test credentials in a shape scanners skip, such as AWS's `EXAMPLE` keys, or allowlist the test path.
gitleaks skipped the AWS documentation key by default, though detect-secrets flagged it. If you put format-valid fake tokens in tests, they trip push protection and every scanner. The cost is test values that look less real.

ROTATE_LEAKED_SECRET_FIRST — Rotate or revoke a leaked secret before any history rewrite.
Rewriting may not be needed once the secret is dead, and you should check the provider's logs for use. If you only rewrite history, GitHub's guide says commits stay reachable in forks, by SHA in cached views, and in pull request refs. The cost is a short outage while clients get the new secret.

SCAN_FULL_HISTORY_NIGHTLY — Scan the full git history for secrets in a nightly job, not on every push.
gitleaks scanned 20,888 commits in 15.5 seconds and trufflehog took 21 seconds on the same repo. A pull request needs only its own commits: `gitleaks git --log-opts="origin/main..HEAD"`. The cost is a leak in old history found within a day.

READ_SCORECARD_CHECKS — Read OpenSSF Scorecard checks for a new dependency as questions, rather than gating on the total score.
Single checks such as Token-Permissions 0 or Maintained 0 did point at real weaknesses; this is a default from a small sample. If you gate on the total, it can mislead: later-hijacked axios scored 7.2 and nx 7.9, above flask at 7.1 and vite at 6.8. The cost is judgement per dependency.

# Output Shape

WRITE_BASELINE_CONFIG — Write the package manager baseline with blocked scripts and an explicit three-day delay.
The values below were each tested against npm 11.19.1 and 12.2.1, pnpm 12.14.0, and uv 0.12.1. The cost is one file per package manager in use.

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

WRITE_CI_GATE_STEPS — Write the CI gate as frozen install, lockfile scan, and secret scan of the pull request's commits, each failing on findings.
Each step below exits non-zero on a finding by default. On a 6,000-file monorepo each ran in under 16 seconds. The cost is about half a minute per pull request.

```sh
npm ci                    # or: pnpm install --frozen-lockfile / uv sync --locked
osv-scanner scan source -r .
gitleaks git --log-opts="origin/main..HEAD"
```

# Validation

CHECK_PACKAGE_EXISTS_CHECK — Confirm each added package has a registry record whose repository matches the intended project.
PICK_VERSION_OLDER_THAN_DELAY_CHECK — Verify no added or upgraded version was published more recently than the configured delay, unless exempted by name.
USE_REGISTRY_VERSION_SPEC_CHECK — Confirm no manifest entry uses `latest`, a git URL, a tarball, or `file:` for a registry package.
WRITE_RELEASE_AGE_EXPLICITLY_CHECK — Verify each package manager in use has its release-age setting written in its config file.
BLOCK_INSTALL_SCRIPTS_CHECK — Confirm installs block dependency scripts and every allowed script is listed by package name.
SCAN_LOCKFILES_WITH_OSV_CHECK — Run `osv-scanner scan source -r .` and confirm every lockfile appears in its "Scanned" lines.
KEEP_DEV_DEPS_IN_SCAN_CHECK — Confirm no scan step passes `--omit=dev` or leaves trivy without `--include-dev-deps`.
MAKE_SCANNERS_FAIL_STEP_CHECK — Confirm each scanner step exits non-zero when given one known vulnerable package or fake secret.
RECORD_IGNORE_WITH_EXPIRY_CHECK — Verify every ignored advisory has an id, a reason, and an expiry date.
SCAN_STAGED_SECRETS_CHECK — Confirm a pre-commit hook runs `gitleaks git --pre-commit --staged`.
REPORT_CHECK — Confirm the change description lists each new package, its reason, any approved script, and any new ignore.

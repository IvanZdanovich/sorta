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

# References

| Situation                                                                      | File                                                                |
| ------------------------------------------------------------------------------ | ------------------------------------------------------------------- |
| Setting up secret scanning for a repo with history or test keys                | `references/gitleaks-history-baseline-and-fake-test-keys.md`        |
| Writing the config files, or a package needs an exemption or an install script | `references/npm-pnpm-uv-release-age-and-install-script-settings.md` |
| Writing CI scan steps, or ordering findings                                    | `references/ci-frozen-install-osv-scan-and-advisory-order.md`       |

# Reasoning Principles

PACKAGE_EXISTS_WITH_INTENDED_REPO_AGE_DOWNLOADS — Look it up in the registry before adding it, because code models invent package names.
Wrong: add one unchecked. An attacker may have registered that name.
Check: each added package has a registry record whose repository matches the intended project.
Why: at least 5.2% of packages in commercial models' code and 21.7% in open models' code did not exist. The guarddog verify mode skipped removed typosquats without a word.

VERSION_OLDER_THAN_RELEASE_AGE_DELAY_NEVER_TODAYS — Hijacked releases of axios, chalk, and debug were live for one to four hours.
Wrong: pin an exact version published today. The delay may not stop it.
Check: no added or upgraded version was published more recently than the configured delay, unless exempted by name.
Why: the default 24-hour delay of pnpm 12.14.0 applies to ranges, but it installed a two-hour-old exact pin.

REGISTRY_VERSION_RANGE_NOT_LATEST_GIT_TARBALL_FILE — Publish a fork before you depend on it; no scanner studied reported the other specs.
Wrong: use a git or `latest` spec. What installs changes with no lockfile change to review.
Check: no manifest entry uses `latest`, a git URL, a tarball, or `file:` for a registry package.

RELEASE_AGE_DELAY_WRITTEN_IN_EVERY_PACKAGE_MANAGER_CONFIG — npm and uv have no default delay, and pnpm's default is not strict.
Wrong: rely on the default. A fresh exact version installs with no warning.
Check: each package manager in use has its release-age setting written in its config file.
Why: older npm versions ignore `min-release-age` silently, so require npm 11.10 or later.

INSTALL_SCRIPTS_BLOCKED_BY_DEFAULT — npm 12 blocks them, pnpm 12 fails the install, and npm 11 needs `ignore-scripts=true` in `.npmrc`.
Wrong: keep npm 11 defaults, which every current Node release bundles. Any package can run code at install.
Check: installs block dependency scripts and every allowed script is listed by package name.
Why: the s1ngularity postinstall used installed agent CLIs with permission-bypass flags to sweep secrets.

OSV_SCANNER_ON_EVERY_LOCKFILE — Run `osv-scanner scan source -r .`, which takes 2 to 3 seconds and calls the OSV API.
Wrong: use npm audit or pip-audit instead. They find 6 and 5, each in its own ecosystem only.
Check: Run `osv-scanner scan source -r .` and confirm every lockfile appears in its "Scanned" lines.
Why: on a seeded repo with uv, pip, and npm files, it found 13 of 13 vulnerable or malicious packages, and only it labelled malware with MAL ids.

DEV_DEPENDENCIES_INCLUDED_IN_SCAN — With trivy, use `trivy fs --include-dev-deps`.
Wrong: keep the defaults. trivy, grype, and `npm audit --omit=dev` drop dev dependencies.
Check: no scan step passes `--omit=dev` or leaves trivy without `--include-dev-deps`.
Why: the fixture's only advisories in the CISA known-exploited list or with a high exploit score were in vite 5.0.0, a dev dependency.

SCANNER_STEP_EXITS_NON_ZERO_PROVEN_WITH_KNOWN_BAD — Pass `--exit-code 1`, `--fail-on high`, `--fail`, or `--exit-non-zero-on-finding`, or use `detect-secrets-hook`.
Wrong: keep the defaults. Trivy, grype, trufflehog, detect-secrets `scan`, and guarddog exit 0 with findings, so a green step can hide them.
Check: each scanner step exits non-zero when given one known vulnerable package or fake secret.

MALICIOUS_PACKAGE_IS_INCIDENT_REMOVE_AND_ROTATE_SECRETS — Rotate every secret that the machine and the CI runner could read at install.
Wrong: handle it like an ordinary advisory, as trivy and grype show it. The code already ran, and the secrets are gone.
Check: each hit has a list of rotated secrets.

IGNORED_ADVISORY_HAS_ID_REASON_EXPIRY — osv-scanner reads `[[IgnoredVulns]]` with `id`, `ignoreUntil`, and `reason` from `osv-scanner.toml`.
Wrong: write an ignore with no expiry. It hides later advisories for the same package.
Check: every ignored advisory has an id, a reason, and an expiry date.

GITLEAKS_PRE_COMMIT_ON_STAGED_CHANGES — Run `gitleaks git --pre-commit --staged`; a secret that never leaves the machine needs no rotation.
Wrong: rely on GitHub push protection instead. Any writer can bypass it.
Check: a pre-commit hook runs `gitleaks git --pre-commit --staged`.
Why: it exited 1 on a staged key and 0 on a clean change, in under 0.1 second.

LEAKED_SECRET_ROTATED_BEFORE_HISTORY_REWRITE — Check the provider's logs for use; a rewrite may not be needed once the secret is dead.
Wrong: only rewrite history. GitHub's guide says commits stay reachable in forks, by SHA in cached views, and in pull request refs.
Check: the old secret no longer works.

SCORECARD_CHECKS_READ_ONE_BY_ONE_NOT_TOTAL — Read single checks, such as Token-Permissions 0 or Maintained 0, as questions; this is a small-sample default.
Wrong: gate on the total. It can mislead.
Check: no gate uses the total score.
Why: later-hijacked axios scored 7.2 and nx 7.9, above flask at 7.1 and vite at 6.8.

# Output Shape

CONFIG_PER_PACKAGE_MANAGER_AND_THREE_CI_GATE_STEPS — See `references/npm-pnpm-uv-release-age-and-install-script-settings.md` and `references/ci-frozen-install-osv-scan-and-advisory-order.md`.
Wrong: write the config and leave CI as it was. A machine without the config still installs the package.
Check: each package manager in use has its config, and CI runs the frozen install and both scans.

# Validation

POINT_CHECKS_PASS_CHECK — Confirm the `Check:` line passes for each point used, here and in the reference files read.
REPORT_CHECK — Confirm the change description lists each new package, its reason, any approved script, and any new ignore.

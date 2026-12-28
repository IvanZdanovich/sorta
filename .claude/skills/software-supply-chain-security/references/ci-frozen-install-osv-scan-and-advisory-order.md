# CI frozen install, OSV scan, and advisory order

PR_BLOCKED_ONLY_ON_FIXABLE_ADVISORY_IN_CHANGED_DEPS — A nightly scan reports the rest, because those advisories come from the database.
Wrong: block on them. Unrelated work stalls until someone disables the gate.
Check: a pull request without dependency changes never fails this gate.

FIX_ORDER_BY_CISA_KEV_AND_EPSS_NEVER_TO_IGNORE — KEV is the CISA known-exploited list, and EPSS is an exploit score.
Wrong: gate on these scores. You may block nothing.
Check: no finding was ignored because of its score.
Why: on a large real monorepo, 0 of 77 CVEs were in the list or scored 0.01 or more.

CI_FROZEN_INSTALL_OSV_SCAN_GITLEAKS_PR_RANGE — Each step exits non-zero on a finding by default, as below.
Wrong: run a plain `npm install` in CI. It can change the lockfile that the scan then reads.
Check: the three steps run on every pull request.
Why: on a 6,000-file monorepo each ran in under 16 seconds.

```sh
npm ci                    # or: pnpm install --frozen-lockfile / uv sync --locked
osv-scanner scan source -r .
gitleaks git --log-opts="origin/main..HEAD"
```

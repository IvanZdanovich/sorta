# Gitleaks history baseline and fake test keys

HISTORY_SECRETS_BASELINED_BEFORE_GATE_BLOCKS — Review the findings once, rotate anything real, and pass `--baseline-path`.
Wrong: turn a gate on without a baseline. It gets disabled.
Check: the gate passes on the unchanged main branch.
Why: on a large real repo, gitleaks reported 112 findings in history, and 10 of 10 sampled generic hits were test values or placeholders.

GITLEAKS_BLOCKS_DETECT_SECRETS_ONLY_FOR_CONFIG_SECRETS — Review must still catch some generic secrets.
Wrong: block with detect-secrets, which alone found a plain password literal. You get noise: 3 decoys hit and 1,111 findings on the real repo.
Check: the blocking step runs gitleaks.
Why: on the seeded repo gitleaks found 11 of 13 secrets with no false alarm, trufflehog 10 or 11, and trivy 6. detect-secrets alone found a plain password literal, but gave 1,111 findings on the real repo.

TEST_SECRETS_IN_FAKE_SHAPE_LIKE_AWS_EXAMPLE — Use AWS's `EXAMPLE` keys, or allowlist the test path.
Wrong: put format-valid fake tokens in tests. They trip push protection and every scanner.
Check: the secret scan passes on the test folder.
Why: gitleaks skipped the AWS documentation key by default, though detect-secrets flagged it.

FULL_HISTORY_SECRET_SCAN_NIGHTLY_PR_ONLY_ITS_COMMITS — For a pull request, run `gitleaks git --log-opts="origin/main..HEAD"`.
Wrong: scan the whole history on every push. Each push waits, and old findings block new work.
Check: no push waits for a scan of the whole history.
Why: gitleaks scanned 20,888 commits in 15.5 seconds and trufflehog took 21 seconds on the same repo.

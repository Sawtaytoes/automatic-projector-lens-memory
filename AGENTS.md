# AGENTS.md

Automatic Projector Lens Memory is a Python MQTT service. It reads playback events
from Home Assistant, resolves the aspect ratio of the current media, and publishes the
matching projector lens-memory mode. Start with [README.md](README.md), then the
[architecture](docs/architecture.md) and the [decision records](docs/decisions/README.md).

## Checks

```sh
pip install -e '.[dev]'
ruff check .
pytest -q
```

CI runs the same two checks on every push and pull request. A change that touches only
`.md` files skips them and runs the decision-record lint instead.

The `Dockerfile` installs the dependencies from `pyproject.toml` before it copies the
source, so a source edit reuses the dependency layer. Keep that order when you change it.

## Independent adversarial review

Before integrating any change in this repository, including an authorized direct push
to the default branch, obtain review from at least one other agent that did not author
the changes. This includes code, tests, dependencies,
configuration, CI, and documentation; scale review depth to the risk. For risky designs,
seek an early challenge as well as review of the final diff. Give the reviewer the
requirements, applicable instructions, base/head SHAs, full diff, and test evidence.
Ask it to find correctness defects, regressions, edge cases, security problems, and
missing verification; a no-findings result is valid. The reviewer labels each finding
confirmed (what breaks, for whom, and how often, with evidence) or possible (no such
evidence, or a setup no real user has). Reviewers inspect and report; they do not
edit, merge, or deploy.

Fix confirmed defects and re-run affected checks. List possible findings on the PR
with a one-line response instead of fixing them in it. Unresolved confirmed defects
block integration. Re-review substantive changes after fixes
or rebases so the final head is covered; a re-review reads only the changes since the
last reviewed revision and the code they touch, not the whole change again. Record reviewer identity, reviewed SHAs,
findings (or none), resolutions, and verification on the PR; for a direct-push workflow,
use a tracked review note instead. Self-review and passing
CI do not replace independent review. If the reviewer is unavailable, retry or use
another authorized agent; report the gate instead of silently waiving it. Only an
explicit owner instruction can waive the review, with its scope recorded in the same
review evidence.
Existing required checks, merge rules, and deployment verification still apply.

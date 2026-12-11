# milktk rename review and polish

Reviewed on 2026-12-11. The naming-only commit is
[`9aab7d2`](https://github.com/deadcoast/personfromvid/commit/9aab7d2da474fc9b87f8e6656a671f87aaea6146).
It was already on `origin/main` when this review began; its local and remote commit IDs matched.
The subsequent polish is a separate commit and does not change the extraction algorithms.

## Rename review

No rename-induced runtime defects were found. Comparing all 123 original tracked files,
including the 59 package files moved to `milktk/`, confirmed the intended name substitutions.
All 59 package modules import, public exports resolve, and the executable, logger, error labels,
configuration prefix, and cache namespace consistently use `milktk`. Dependency versions did
not change. GitHub repository identifiers and upstream attribution retain their real names.

## Findings addressed

| Finding | Resolution |
| --- | --- |
| Installed wheels reported `1.0.1` while package metadata was `1.4.1`. Editable installs hid this existing defect. | Version reporting reads installed distribution metadata first, with a validated source-checkout fallback and `0+unknown` when unavailable. Eleven regressions cover these cases. |
| Piped dry-run output inserted line breaks inside long source/destination paths. | Plain Click output preserves each complete route on one line; a narrow-console regression covers paths with spaces. |
| Windows tests deleted still-open temporary files and assumed Unix permission behavior. | Temporary-file fixtures close their handles; permission failures are simulated deterministically. Directory-creation failure tests stay inside their temporary directory. |
| CLI integration tests launched an unrelated global Python interpreter. | Subprocesses use the test environment's `sys.executable`. |
| Renamed documentation implied that the `milktk` distribution had already been published, and some source links pointed at the wrong repository. | Installation is source-first; metadata and clone links target this fork. Publishing documentation distinguishes the existing release-triggered workflow from manual uploads. |
| Current-looking release and quality reports were inherited snapshots. | Historical reports are labeled accordingly. The README no longer advertises unimplemented environment-variable overrides. |
| Ruff flagged existing `Optional` annotations despite the project's policy allowing them. | The ignore list follows the rule split from `UP007` to `UP045`; the retired `UP038` entry is removed. No annotation rewrite was performed. |

## Validation

- Full unit and integration suite: **796 passed, 3 skipped** using the project's Python 3.10 environment.
- `ruff check milktk tests`: passed with the configured policy.
- Package build and Twine metadata checks: passed.
- An isolated wheel installation, launched outside the checkout, reports `1.4.1` in distribution
  metadata, package `__version__`, command/module `--version`, and help headers.
- Command/module help and recursive dry runs work with spaces, mixed-case video extensions,
  local output folders, and explicit destinations. Dry runs create no output files.
- A real CPU extraction of the complete repository video fixture produced **10 readable JPGs:
  5 person crops and 5 face crops**, using the renamed application's default cache namespace.
- `uv lock --check` and `git diff --check`: passed.
- The original rename had no GitHub push workflow runs or status checks. The repository's
  configured workflow publishes on a GitHub release; a successful push is not a CI result.

The initial failing test logs were retained locally under `.venv/` during the review. The three
skipped integration cases remain explicit skips in the existing suite; this report does not
count them as passed. No PyPI release was published as part of this work.

## Remaining boundaries

- `LICENSE` contains a permissive opening followed by GPLv3 text, while package metadata names
  GPL-3.0-or-later. This inherited ambiguity requires a maintainer decision. License text,
  copyright attribution, and license metadata were preserved.
- Environment-variable overrides remain unimplemented. Use CLI options or YAML/JSON
  configuration files; implementing environment loading is separate functionality.
- Cache/state directories use the new application name. Existing caches under the old name
  are not automatically migrated.
- The pipeline still selects quality-filtered detections rather than every appearance, and
  does not establish persistent identities across videos. The existing face-orientation
  filter and selection behavior are unchanged.

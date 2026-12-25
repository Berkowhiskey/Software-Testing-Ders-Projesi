# Continuous Integration

Status: Phase C, step 1–2. Every run ID, outcome, count and version below was read from GitHub with the GitHub CLI and saved under `evidence/ci/` by `tools/ci_evidence.py` (or `tools/run_and_log.py`). Screenshots were taken by Berk in the GitHub web interface.

Repository: https://github.com/Berkowhiskey/Software-Testing-Ders-Projesi (Actions tab: `/actions`).

## 1. Workflow inspection (`.github/workflows/tests.yml`)

The workflow is the supplied file, unchanged since `baseline-original`.

| Aspect | Configuration | Observed in the logs |
|---|---|---|
| Name | `Bookstore tests`, one job `test` | |
| Trigger | `on: [push, pull_request]`: every push to any branch **or tag**, and every pull request | Tag pushes also started runs (`baseline-original`, `tests-v1`, `fixed`, see §4) |
| Runner | `runs-on: ubuntu-latest` | `Image: ubuntu-26.04` |
| Checkout | `actions/checkout@v4` | |
| Python | `actions/setup-python@v5` with `python-version: '3.12'` (latest 3.12 patch release) | `Successfully set up CPython (3.12.16)` |
| Install | `python -m pip install -r requirements.txt` (`pytest>=8,<9`, `pytest-cov>=5,<8`) | `pytest-8.4.2 pytest-cov-7.1.0 coverage-7.18.0` (and their dependencies) |
| Test + coverage | `python -m pytest -v --cov=bookstore --cov-branch --cov-report=term-missing --cov-report=xml` | `configfile: pytest.ini`, `testpaths: tests`, `collected 99 items` |
| Artifact | `actions/upload-artifact@v4`, name `coverage`, path `coverage.xml`, `if: always()` | Uploaded in green **and** red runs (step 6 succeeded in run 2) |

How a failure is reported: pytest exits with code 1 when any test fails, so the step fails, the job is marked `failure`, and GitHub shows a red cross on the commit. The upload step still runs because of `if: always()`. Without it, the coverage report of a failing run would be lost.

The pytest command gives no test path, so pytest uses `testpaths = tests` from `pytest.ini`. This is what keeps `flaky_demo/` (Phase C, step 3) out of CI.

**Local versus CI environment.** Local runs used Windows 11 with Python 3.12.14. CI used Ubuntu 26.04 with Python 3.12.16. pytest, pytest-cov and coverage had the same versions in both (8.4.2, 7.1.0, 7.18.0). `requirements.txt` gives version ranges, not exact pins, so a future CI run could install a newer release than the one used locally (see §6).

## 2. The three recorded runs

The brief asks for a green run, a run on a temporary fault that the tests should detect, and a green run after reverting it. All three are consecutive pushes to `main`.

| # | Purpose | Commit | Run ID | Result | Tests | Statement | Branch | Evidence |
|---|---|---|---|---|---|---|---|---|
| 1 | green on corrected code | `629ab6e` | [51751897234](https://github.com/Berkowhiskey/Software-Testing-Ders-Projesi/actions/runs/51751897234) | **success** | 99 passed | 50/50 = 100.00% | 26/26 = 100.00% | `evidence/ci/run1_green/` |
| 2 | temporary fault | `50718b5` | [51752284317](https://github.com/Berkowhiskey/Software-Testing-Ders-Projesi/actions/runs/51752284317) | **failure** | **6 failed**, 93 passed | 50/50 = 100.00% | 26/26 = 100.00% | `evidence/ci/run2_fault/` |
| 3 | revert | `59482a6` | [51757676554](https://github.com/Berkowhiskey/Software-Testing-Ders-Projesi/actions/runs/51757676554) | **success** | 99 passed | 50/50 = 100.00% | 26/26 = 100.00% | `evidence/ci/run3_revert/` |

Coverage values are computed from the `coverage.xml` artifact each run uploaded (`lines-covered/lines-valid`, `branches-covered/branches-valid`).

Before run 1, `git diff --exit-code fixed HEAD -- bookstore/ tests/` showed that the code and tests were identical to the `fixed` tag. Commit `629ab6e` only adds `tools/ci_evidence.py`.

### 2.1 Run 2: the temporary fault

**Change** (commit `50718b5`, `ci-demo:` prefix, one line):

```diff
 def shipping_fee(subtotal, premium, express):
     if subtotal < 0:
         raise ValueError('negative subtotal')
-    if subtotal >= 15000:
+    if subtotal > 15000:
         return 0
```

This breaks REQ-P5 ("free for subtotals of at least 15,000"): an order of exactly 15,000 cents loses free shipping. It is a realistic off-by-one regression and the same change as mutation M02 (`docs/mutation.md`).

**Prediction, written before the push.** The mutation experiment recorded which tests kill M02. The prediction was that these six expanded tests would fail: BV-P-12, BV-P-15, BV-P-17, OT-07, OT-08 and OI-03. The prediction also said both starter tests would pass. The commit message states this prediction.

**Local check before the push** (on commit `50718b5`, clean tree):

| Suite | Result | Evidence |
|---|---|---|
| expanded (CI command) | 6 failed, 93 passed, exit code 1 | `evidence/ci/run2_fault/local_expanded_on_fault_commit.txt` |
| starter only | 2 passed, exit code 0 | `evidence/ci/run2_fault/local_starter_on_fault_commit.txt` |

**CI result.** Steps 1–4 succeeded. Step 5 (pytest) failed with `Process completed with exit code 1`. Step 6 still uploaded `coverage.xml`. Step 11 (the post step of setup-python) was skipped. The CI log lists these six failures:

| Test (design item) | Requirement | CI actual | Expected (from the requirement) |
|---|---|---|---|
| `test_shipping_fee_boundaries[BV-P-12_standard_15000_at_threshold]` | REQ-P5 | 1000 | 0 |
| `test_shipping_fee_boundaries[BV-P-15_premium_15000_at_threshold]` | REQ-P5 | 500 | 0 |
| `test_shipping_fee_boundaries[BV-P-17_express_15000_at_threshold]` | REQ-P5 | 1500 | 0 |
| `test_order_total[OT-07_premium_15000_free_on_original]` | REQ-P5, P6, P8 | 13250 | 12750 = 15000 − 2250 (15%) + 0 |
| `test_order_total[OT-08_coupon_express_15000_free_on_original]` | REQ-P5, P6, P8 | 15750 | 14250 = 15000 − 750 (5%) + 0 |
| `test_place_stores_calculated_total[OI-03_coupon_express_15000]` | REQ-O4, P5 | total 15750 | total 14250 |

The set of failing node IDs in the CI log was compared with the local run using `diff`, and the two sets are **identical**. It is also the set the mutation experiment predicted. So the CI on Ubuntu reproduced exactly what was measured locally on Windows.

**Reading the failure.** All six failures use a subtotal of exactly 15,000. The neighbouring boundary tests still passed in the same run:
- at 14,999: BV-P-11, BV-P-14, BV-P-16 and OT-06
- at 15,001: BV-P-13

This pattern points to the boundary `>=` versus `>` on the shipping threshold. The starter suite never uses 15,000, so CI with only the starter tests would have stayed green on this regression.

**Coverage did not change.** The red run still reports 100% statement and 100% branch coverage. The faulty line was executed by many tests. Only the tests that used the boundary input and asserted the exact amount detected the fault. Executing a line is not the same as checking it.

### 2.2 Run 3: the revert

Commit `59482a6` was created with `git revert --no-commit HEAD` and a `ci-demo:` message naming the reverted commit. History was not rewritten and no force push was needed.

Before the push:
- `git diff --exit-code fixed HEAD -- bookstore/ tests/` was empty.
- The local run gave 99 passed, 50/50 statements and 26/26 branches (`evidence/ci/run3_revert/local_expanded_on_revert_commit.txt`).

CI then reported success with 99 passed.

The final code contains no fault: `bookstore/` at `59482a6` is byte-identical to the `fixed` tag.

## 3. Evidence files

Each of `evidence/ci/run1_green/`, `run2_fault/` and `run3_revert/` contains a `ci/` folder with the files fetched from GitHub, plus `annotations.txt` and the local runs. `evidence/ci/history/<label>/` has the same layout as a `ci/` folder.

| Path | Content |
|---|---|
| `…/ci/run.json` | run metadata from `gh run view --json`: URL, commit, event, conclusion, timestamps, step conclusions |
| `…/ci/run_view.txt` | `gh run view` as printed |
| `…/ci/log.txt` | complete job log (`gh run view --log`) |
| `…/ci/log_failed.txt` | log of the failed step only (`gh run view --log-failed`); red runs only |
| `…/ci/artifact/coverage.xml` | the coverage artifact uploaded by that run |
| `…/ci/summary.txt` | values extracted from the files above, each with its source |
| `run*/annotations.txt` | annotations of the job (`gh api …/check-runs/<job>/annotations`) |
| `evidence/ci/run2_fault/local_*.txt`, `run3_revert/local_*.txt` | local runs on the same commits, before the push |
| `evidence/ci/gh_run_list.txt` | all workflow runs of the repository at the time of writing |
| `evidence/ci/history/` | two earlier runs used in §4 |
| `evidence/ci/screenshots/` | screenshots taken in the GitHub web interface |

Screenshots:
- `run2_fault_failed_pytest_step.png`: run 2, with the pytest step marked as failed and its log open.
- `run3_revert_green_summary.png`: run 3, with all steps succeeded and "1 warning" (§5).
- `history_actions_list_tests_v1_red.png`: the Actions list after the `tests-v1` push, with runs #3 and #4 red on the original code.

## 4. CI over the whole project (regression history)

`evidence/ci/gh_run_list.txt` lists every run of the workflow. In chronological order:

| Run ID | Ref | Commit | Result | Meaning |
|---|---|---|---|---|
| 51471262609 | main | `890adb1` | success | starter suite on original code (Phase 0) |
| 51477496059 | tag `baseline-original` | `57bbee3` | success | same code, tag push |
| 51488599705 | main | `1293611` | **failure** | expanded suite (`tests-v1`) on original code: 8 failed, 91 passed |
| 51488606640 | tag `tests-v1` | `1293611` | **failure** | same commit, tag push |
| 51490253644 | main | `eda9ab3` | **failure** | defect documentation, code still original |
| 51600324810 | main | `ed7d6fc` | success | after the three defect fixes: 99 passed |
| 51600343889 | tag `fixed` | `ed7d6fc` | success | same commit, tag push |
| 51601844770 | main | `5681804` | success | coverage docs |
| 51690058406 | main | `55d497d` | success | mutation docs |
| 51751897234 | main | `629ab6e` | success | **run 1** |
| 51752284317 | main | `50718b5` | **failure** | **run 2** (temporary fault) |
| 51757676554 | main | `59482a6` | success | **run 3** (revert) |

For the first red run (51488599705) and the first green run after the fixes (51600324810), the same evidence was saved in `evidence/ci/history/`.

The eight failing node IDs of run 51488599705 were compared with the local Phase B run (`evidence/02_expanded_on_original/01_pytest_v.txt`). The two sets are identical. These are the reproducing tests of DEF-01, DEF-02 and DEF-03 (`docs/defects.md`).

The three fix commits (`a4bd000`, `5b89e4c`, `3760dba`) were pushed together with `ed7d6fc`, so CI has no run for each fix separately. The per-fix verification is the local evidence in `evidence/03_after_fixes/` (8 → 5 → 2 → 0 failures).

## 5. Observations

- **Node.js 20 deprecation warning.** Each of the three runs has one annotation of level `warning`: "Node.js 20 is deprecated. The following actions target Node.js 20 but are being forced to run on Node.js 24: actions/checkout@v4, actions/setup-python@v5, actions/upload-artifact@v4." This is about the runner infrastructure, not the tests. It did not affect any outcome.
  - The fix would be newer major versions of the three actions. This means changing the supplied workflow, which we deliberately did not do, so that the CI evidence was produced by the workflow as supplied.
  - Run 2 additionally has the `failure` annotation `Process completed with exit code 1`.
- **Tag pushes start extra runs.** Because of `on: push` without branch filters, pushing a tag runs the whole workflow again on the same commit. For this reason no tags were created for the CI demonstration commits.
- **Run time.** Every run took 17–38 s in total (`gh_run_list.txt`). In runs 1–3, the install step took 4 s and the pytest step 1–2 s (step timestamps in `run.json`). CI feedback arrived within a minute of each push.

## 6. Limitations of the CI set-up

- **Dependencies are not pinned.** `requirements.txt` allows ranges, so two runs can install different versions. The installed versions are recorded in each run's log and summary.
- **One environment only.** There is a single job on Ubuntu with Python 3.12: no OS or Python-version matrix. We ran Windows locally, and it gave the same results, but CI itself does not test Windows.
- **No coverage gate.** Coverage is measured and uploaded but never enforced. A drop in coverage would not turn the build red. Only failing tests do.
- **No dependency cache.** `pip install` runs from scratch each time. This is acceptable at 4 s.
- **CI is only as good as the suite.** Section 2.1 shows this: with only the starter tests, run 2 would have been green. The workflow detected the regression only because the expanded suite contains a boundary test at exactly 15,000.

## 7. Reproduction

```powershell
# fetch the evidence of any run (needs an authenticated GitHub CLI)
.venv\Scripts\python tools\ci_evidence.py <run-id> --out evidence/ci/<label>

# list the runs
gh run list -L 30

# the temporary fault and its revert
git show 50718b5
git show 59482a6
git diff fixed 59482a6 -- bookstore/ tests/    # empty
```

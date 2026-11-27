# RetailPulse — independent audit and corrective acceptance

**Status: corrective audit completed, implementation published and exact-revision GitHub CI verified.** This report supersedes broad completion claims in the earlier delivery evidence. No production-readiness certification is made.

## Scope and method

The independent baseline review inspected production Python, all ten SQL analyses, database/schema behavior, packaging, Docker/CI, tests, source/model artifacts and documentation at `339f03a`. It reproduced defects despite a historical 73-test green suite. The corrective work uses Python 3.11 and the updated pinned environment. Regressions use invented fixtures, actual Excel roundtrips, real PostgreSQL transactions and the actual Streamlit entry point—not fabricated API responses. There is no REST API in this project.

## Confirmed findings and corrections

| Finding | Severity | Correction and regression evidence |
|---|---|---|
| SRC-001: integer multiplication/sums wrap into finite wrong revenue | High | Convert to float64 before multiplication, cancellation sign arithmetic and sums; reject nonfinite lines/totals. `test_integer_arithmetic_never_wraps_before_conversion`. |
| SRC-002: failed refresh publishes new data beside old provenance | High | Build privately, serialize cooperating writers with leases, promote only after successful stages, roll back publication errors. Reader count/revenue checks and version-2 byte hashes reject inconsistent artifacts. Snapshot publication/reader tests inject model, database and rename failures. |
| SEC-001: pinned Pillow has reported security advisories | High, conditional exposure | Upgrade Pillow and its compatible Streamlit/Python constraints. Advisory scan and dependency compatibility are separate gates. A reported advisory does not prove this app was exploited. |
| SRC-003 / AN-004: uniform silhouette sample misses rare cluster and aborts ETL | Medium | Keep fitted labels; report null silhouette and an explicit unavailable reason. Do not change to an unlabeled biased sampling scheme or invent a score. Two rare-cluster configurations and ordinary-score equivalence tested. |
| SRC-004: Excel text identifiers lose leading zeros | Medium | Preserve object cell types and literal text before numeric-only canonicalization. Real XLSX/CSV roundtrip regressions. Numeric-cell display formatting cannot recover zeros absent from the stored value. |
| SRC-005 / AN-003: string-only hashing collapses distinct retained source lines | Medium | Type-tagged, JSON-framed source identity; reject duplicate retained identities before publication. Mixed numeric/text XLSX descriptions retain distinct primary keys. |
| SRC-006: TRUNCATE makes an established repeatable-read snapshot see zero facts | Medium | Ordered transactional DELETE/COPY, with FK lookup indexes. Real PostgreSQL regression sees the old complete snapshot while a new connection sees the replacement. |
| AN-001: default NA parsing discards literal NA/NULL business labels | Medium | Treat empty source fields as missing, not arbitrary pandas NA-token strings. Both file formats tested. |
| AN-002: unconditional `.0` removal merges text customers | Medium | Canonicalize genuinely numeric cells only; preserve text `001.0` and `123.0`. |
| SAFE-001: integration tests can accidentally target a non-test database | Medium | Autouse guard refuses destructive PostgreSQL tests unless the URL names `retailpulse_test`. Subprocess regression verifies refusal before connection. |
| AN-005: metric arrays broadcast or propagate NaN/overflow | Low | Require equal, finite, nonempty 1-D inputs; scaled RMSE and guarded outputs. Invalid shapes, scalars, NaN, infinity and extreme magnitudes tested. |
| UI-001: a one-observation line chart appears empty | Low | Render a marker on single-observation scatter/line traces; focused rendering regression. |

No fabricated published measurements or demonstrated forecast leakage were found by the independent analytics review. Stored JSON and screenshots are historical measurements, not automatically fabricated because they are static. Historical passing tests were insufficient coverage, not proof the new failures were impossible.

## Executed evidence so far

- Fresh corrected **all-sheet UCI ingestion**, without a parsed-cache or synthetic substitution: **1,067,371 raw; 34,335 duplicates; 6,019 quarantined; 1,027,017 accepted**. Measured signed net **£19,013,462.698**, positive-line gross **£20,476,260.448**, returns **£1,462,797.750**, within the documented binary-float tolerance.
- Full source pipeline elapsed **426.82 seconds** on this particular machine/run. This is not a throughput SLA or a cross-machine benchmark. Core implementation hashes were checked against those executed.
- Corrected full-data clustering: **5,878** known positive purchasers; KMeans silhouette **0.3640874593**, agglomerative **0.3306649753**, reproducible uniform sample of 2,000.
- Full-data chronological refits reproduce selection of Holt–Winters on validation. Final-test MAE is **£13,590.86/day**, versus naive **£10,880.10/day**. The selected model loses on final test; no forecast improvement is claimed.
- Real isolated PostgreSQL affected-suite run: **7 passed**, covering the SQL catalog, repeat loads, rollback, cohort semantics and the new repeatable-read regression.
- Initial integrated corrective run: **103 passed, 1 failed**. The failed UI test copied a full-source manifest onto a five-row returns-only fixture; the new reconciliation check correctly refused it. The fixture now writes honest matching metadata; that test and the database refusal regression both passed. The subsequent settled candidate passed **104 tests with zero failures, errors or skips** in a fresh clone with the exact staged candidate applied, fresh Python 3.11 environment and empty generated-data storage. README installation/sample commands, import isolation, pip check and Ruff all passed. Test duration: **96.326 seconds**. The clone overlay method and dedicated database/scratch overrides are recorded explicitly.
- Ruff passed; `pip check` passed. All installed application/test versions matched the pins with no unpinned extras other than installer/package metadata.
- Updated Docker image built successfully. A genuinely empty non-editable container, with networking disabled, generated the labeled sample once and rendered **all seven pages with charts and downloads**, using a version-2 manifest. Empty-filter reruns did not regenerate the source.

Structured local acceptance is recorded in `reports/AUDIT_RESULTS.json`; [corrective review and canonical hashes](reports/AUDIT_CODE_REVIEW.json) independently approve the executable changes. The corrected million-row exports were loaded twice on an isolated PostgreSQL server in **97.41 and 117.52 seconds**; all ten SQL analyses ran and monthly results matched Pandas. The actual browser rendered all seven pages without captured exceptions, parsed a real quality CSV, verified a France filter against an independently computed total and handled an empty selection. GitHub Actions run **46048379602** succeeded on implementation **333d6ccce699f0c21c6a5c04de1b348bfae433eb** after an actual fresh checkout/install, Ruff, **104 tests with zero failures/skips**, and the PostgreSQL sample CLI. [Exact remote evidence](reports/AUDIT_CI_RESULT.json) records the tested SHA. A final documentation/evidence-only follow-up retains unchanged executable hashes; it is not represented as a second CI-tested implementation. Earlier CI and review JSON files identify older exact revisions; they must not be presented as approval of unreviewed later code.

## Verified features and requested deliverables

- [Evidence-linked feature list](reports/VERIFIED_FEATURES.md)
- Actual execution/evaluation results: this report and final `reports/AUDIT_RESULTS.json`
- [Known limitations](docs/LIMITATIONS.md)
- [Final resume bullets](RESUME_BULLETS.md)
- [36 project-specific interview questions and answers](docs/INTERVIEW_PREPARATION.md)
- [Timed two-minute demonstration](docs/DEMO_SCRIPT.md)
- [Beginner-friendly component guide](docs/BEGINNER_GUIDE.md)

## Remaining boundaries and hiring assessment

This is a substantive fresher portfolio application demonstrating data engineering, SQL/BI reasoning, testing, model evaluation and honest failure analysis. A developer should be able to explain revenue denominators, duplicate/adjustment sensitivities, text identity, transaction isolation, sample-based silhouette limits and why validation selection does not guarantee a better final test.

It is not a senior-scale distributed platform or a production accounting system. Filesystem promotion is not a distributed transaction with PostgreSQL, and two directory renames are not one global atomic operation. Power loss/forced termination, rollback failure and stale leases require operator recovery. DELETE has vacuum/storage costs. Legacy manifests do not have cryptographic artifact integrity. Local hashes detect mismatches, not malicious rewriting of both metadata and data. Financial arithmetic is binary floating point, not an exact decimal ledger; Excel and clustering are in-memory.

The source duplicate-removal policy changes signed revenue by **£431,716.87** relative to retaining valid duplicate copies; five quarantined negative-price records total **−£158,676.14**. These are policy sensitivities, not extra sales or an assertion that the chosen policy is universally correct. Historical boundaries, unknown customers and observational data limit business inference.

Power BI CSVs, relationships, DAX and a manual build guide are supplied. **Power BI Desktop/DAX/PBIX execution is not verified**, and no cloud deployment, commercial uplift, profit, inventory, calibrated uncertainty or production security certification is claimed.

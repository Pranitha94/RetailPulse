# Review findings and correction evidence

The initial source review blocked publication. The corrected candidate was then exercised by the parent acceptance commands; independent corrective approval is tracked in [VERIFICATION.md](VERIFICATION.md). No production or commercial impact is claimed.

| Finding | Reproduction / risk | Correction and executed evidence |
|---|---|---|
| Downloaded CSV formula injection | A product label `=1+1` reached the spreadsheet CSV unchanged. | Dashboard aggregate text is escaped for formula-leading ASCII/full-width characters after whitespace/control prefixes; all CSV fields are quoted. Numeric negative values and source/warehouse identifiers are preserved. Export regression cases passed in the integrated suite. Initial-import protection only; save/reopen limitations are documented. |
| Fresh noneditable container startup | The old installed module derived its root from `site-packages`; an actually empty container failed to create `/app/data/processed/sample`. Parent reproduced this with an assertion failure. | Project root is current working directory or explicit `RETAILPULSE_PROJECT_ROOT`. Corrected empty `docker run --rm` began with no transactions file, resolved root `/app`, auto-generated the sample, rendered all seven pages, and did not regenerate the sample on rerun. Missing external sources remain errors. |
| Mixed valid timestamps lost a return | Date-only purchase plus valid timestamped cancellation could produce net 10 instead of 0. | Element-wise mixed-format parsing retains both valid dates while rejecting invalid input. ETL regression checks net zero and unchanged business identifiers. |
| Cohort observation ended at the last purchase | January purchase followed by March return omitted observable February/March zero activity. | Python and SQL now use the complete accepted transaction horizon, including returns and unknown-customer activity. Real PostgreSQL regressions check parity, zero periods and truncated selected windows in the dedicated test database. |
| Finite inputs produced infinite revenue | Quantity/price multiplication, decimal rounding or summation could overflow and fail report serialization late. | Nonfinite computed revenue is quarantined; nonfinite financial aggregates fail before processed files/reports are written. Mixed valid/invalid and all-invalid inputs, positive/negative aggregates and analytics helpers are covered by passing regressions. |
| Reported credential mismatch | A review interpreted displayed `***` URL masks as literal source. | No mismatch existed in the actual files or canonical bundle. Local comparisons verified CI password equality and Compose interpolation without exposing values. The corrected running Compose app authenticated using its original configured URL. CI now deliberately uses `retailpulse_test` for service, health check and client so isolated cohort tests execute rather than skip. |

## Parent-run acceptance

- Integrated native suite: **73 passed, zero skipped/failures/errors**; Ruff passed.
- Corrected Docker image built; genuine empty-container first run and all seven pages passed.
- The running demo was read back healthy; its HTTP health endpoint returned `ok`.
- Corrected full-source revalidation used **all 1,067,371 unchanged original workbook rows**, reused only the locally parsed source to avoid duplicate Excel reading, and loaded **1,027,017** accepted fact rows. No resampling or synthetic substitution occurred.
- Archive SHA-256, quality counts and financial totals are unchanged. Full-source monthly SQL/Pandas and Power BI fact export checks passed again; exact SQL net remains **19013462.698 GBP**.

Execution evidence is based on actual acceptance commands, not an implementation completion claim. Raw local logs are not published because they contain machine metadata; reviewed aggregate evidence is in the verification and JSON reports.

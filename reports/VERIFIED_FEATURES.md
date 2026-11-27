# Verified feature list — RetailPulse corrective audit

Current closing status and detailed boundaries: [AUDIT_REPORT.md](../AUDIT_REPORT.md). This list distinguishes executed capabilities from configuration and manual deliverables.

| Feature | Actual evidence | Boundary |
|---|---|---|
| UCI download, provenance and all-sheet ingestion | Corrected fresh full-workbook run: 1,067,371 rows; measured archive hash/size; financial reconciliation | Cached archive bytes are hashed, not authenticated against a publisher signature; in-memory ingestion |
| Cleaning, returns, cancellations and unknown-customer revenue | Full-source reconciliation plus exact synthetic/Excel regression oracles | Duplicate/adjustment rules are explicit policies, not a certified accounting oracle |
| Literal CSV/Excel identifiers and unique retained line keys | Text/numeric-cell roundtrips, NA/NULL labels, leading zeros and typed identity tests | Numeric Excel display-only zeros cannot be recovered; key algorithm changed, so regenerate complete snapshots |
| Failure-safe local publication and data/report pairing | Injected model/database/rename failures; byte-for-byte old snapshot preservation; hash/reconciliation reader tests | Not a global filesystem/database commit or a power-loss recovery journal |
| PostgreSQL five-table star model | Real isolated PostgreSQL repeat-load, FK/key, rollback and repeatable-read tests | Full replacement; no CDC, schema migration or multi-query READ COMMITTED snapshot guarantee |
| Ten PostgreSQL analytics | All queries executed on real PostgreSQL; monthly revenue and cohort oracle checks | Query execution alone does not prove every business interpretation |
| RFM, cohort retention and clustering | Full-data 5,878-purchaser scores reproduced; filtered/unknown/returns and rare-cluster tests | Rule labels are heuristics; no causal lift or churn truth labels |
| Chronological forecasting | Actual full-data validation/test refits; final naive MAE beats selected Holt–Winters | Global historical continuation; no prediction intervals or superiority claim |
| Seven-page dashboard and aggregate downloads | Empty upgraded container rendered all seven pages with charts/downloads; actual AppTest filtering/export checks | Not live warehouse querying or a production authentication/accessibility certification |
| CSV formula-like text protection | Parameterized export tests, including whitespace/control/full-width prefixes | Initial import only; save/reopen can strip escapes; raw star exports preserve literal keys |
| Updated compatible dependencies and packaging | New Python 3.11 environment matched pins; pip check and rebuilt non-root image passed | Advisory findings and remote CI are recorded separately, not inferred from pip check |
| Power BI integration materials | Five real CSV tables, schema/relationships, DAX and manual guide | No executed PBIX, DAX evaluation or published service report |

The final native clean-clone candidate passed **104 tests with zero failures, errors or skips**; installation, sample CLI, pip check and Ruff passed. Full-source and repeated million-row SQL verification, empty packaged-container checks and real browser checks are in `AUDIT_RESULTS.json`. GitHub Actions **46048379602** passed the same **104 tests**, Ruff and the PostgreSQL sample CLI on exact implementation `333d6ccce699f0c21c6a5c04de1b348bfae433eb`; see `AUDIT_CI_RESULT.json`. A documentation-only follow-up is not a separate tested implementation.

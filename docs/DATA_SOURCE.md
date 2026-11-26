# Data source, attribution, and provenance

## Historical dataset

**Online Retail II**, created by **Daqing Chen**, is hosted by the UCI Machine Learning Repository. UCI's citation identifies it as Chen (2012), DOI **10.24432/C5CG6D**, and lists **CC BY 4.0** as its dataset license.[1]

UCI describes transactions from a UK non-store retailer between **December 1, 2009 and December 9, 2011**, records missing values, and lists **1,067,371 instances**. That instance count is source metadata, **not a claim that this checkout has processed that many rows successfully**. Prices are denominated in sterling; invoice identifiers beginning with `c` denote cancellation.[1]

Suggested attribution for a report using the real data:

> Data: Daqing Chen, Online Retail II (2012), UCI Machine Learning Repository, DOI 10.24432/C5CG6D. Dataset license: CC BY 4.0. RetailPulse applies documented cleaning and analytical transformations; outputs are not endorsed by the dataset creator.

The code's [MIT license](../LICENSE) does not replace the dataset's separate license. Retain source attribution with derived reports. For definitive license terms, follow the Creative Commons license link on the official UCI record.[1]

## Retrieval implemented here

The exact archive URL used by `etl.download` is:

```text
https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip
```

The downloader caches `data/raw/online_retail_ii.zip`, streams new downloads into a `.part` file before rename, computes SHA-256 over the local archive bytes, and extracts the expected workbook. `ingest` concatenates all workbook sheets with sheet provenance. Cleaning policies in [DATA_DICTIONARY.md](DATA_DICTIONARY.md) are RetailPulse decisions, not claims about UCI's recommended treatment.

Each UCI run writes `reports/uci/provenance.json` with `source`, archive `url`, `doi`, `license`, measured `sha256`, and `archive_bytes`. No checksum or successful full-run result is hardcoded in this document. A cached file is hashed, but there is no signed upstream manifest comparison. Remove/re-download a corrupt cache deliberately rather than assuming the existing filename proves integrity.

The UCI web description uses conceptual labels such as `InvoiceNo`, `UnitPrice`, and `CustomerID`, whereas this implementation expects the workbook headers `Invoice`, `Price`, and `Customer ID`. Custom CSVs must follow the [exact input contract](DATA_DICTIONARY.md); field aliases are not automatically inferred.

## Source modes must remain visible

| CLI mode | Meaning | Evidence boundary |
|---|---|---|
| `sample` | Seeded generated transactions (`seed=42`), artificial products and country mix. | Offline demonstration only; not sampled UCI observations and not a commercial finding. |
| `uci` | Downloaded historical UCI workbook, all sheets. | Measured results only after a completed local run; check manifest/provenance and verification. |
| `file` | A user-provided compatible CSV/workbook. | Label is `USER PROVIDED FILE`; rights, quality, date scope, and authenticity are the user's responsibility. No file hash is currently recorded. |

Choose distinct `--output` and `--reports` paths explicitly. The CLI defaults stay pointed at sample folders even if the mode argument changes. Generated manifests identify mode; charts, screenshots, Power BI titles, and resume statements should retain that distinction.

## Data handling and publication

Raw workbooks and line/customer-level processed artifacts are local and gitignored. Source customer identifiers are pseudonymous identifiers, not permission to publish individual purchasing histories. Hash-derived warehouse keys are not anonymization. Publish reviewed aggregates, explanatory code, and non-identifying screenshots rather than customer records. No names, emails, payment information, or personal credentials are needed to run this project.

See [verification](../reports/VERIFICATION.md) for what was actually executed, and [limitations](LIMITATIONS.md) for the implications of missing identities, partial calendar boundaries, and historical sampling.

## Sources

[1] https://archive.ics.uci.edu/dataset/502/online%2Bretail%2Bii

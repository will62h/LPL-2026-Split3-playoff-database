# Sources and provenance

- Match index: https://pem.lol/lpl/2026/split-3/matches
- Reviewed series URLs: `scripts/playoff_match_urls.csv`.
- Record-level match provenance: `data/raw/source_map.csv`.
- Metadata research: `data/reference/research_records.json` contains the original researched values and source links.
- Actual import decisions and withheld values: `reports/data_audit.json`.
- The original project research was compiled on November 5, 2026. No fresh web verification is implied by packaging this repository.

Raw metadata research and processed SQL values intentionally differ. The preparation script accepts only supported headquarters evidence and withholds ambiguous birthday/debut values. The processed CSVs and SQL seed, rather than every candidate in the research records, define the database snapshot.

Structured match JSON snapshots are retained for reproducibility. Full page HTML, browser state, credentials, and connection exports are not included. Refreshing the extractor is optional and accesses the source site; consider its current access terms before automated collection. Third-party data is included for source-attributed academic analysis; no redistribution license has been verified or granted by this project.

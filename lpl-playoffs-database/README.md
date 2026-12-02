# LPL Playoffs Match and Player Performance Database

A relational database and reproducible data pipeline for the **2026 LPL Split 3 main playoffs**, built by **Sheng Huang (William)** for LIS 464. It turns match pages into five related tables and seven SQL views for exploring rosters, series results, game statistics, player averages, and champion performance.

## Project snapshot

| Coverage | Value |
|---|---:|
| Dates | August 29–September 13, 2026 |
| Teams | 8 |
| Players who appeared | 41 |
| Best-of-five series | 12 |
| Games | 49 |
| Player appearances | 490 |
| Physical fields / foreign keys / views | 33 / 8 / 7 |

The population includes the main playoff bracket only. Group-stage and Knights Road qualification series are excluded. Eight teams is the actual population, rather than an artificial ten-team sample.

## Database design

![Final entity relationship diagram](docs/LIS464_ERD_Huang.png)

`Team`, `Player`, `Series`, and `Game` are entity tables. `PlayerGameStats` links players and games using a composite primary key. Team affiliations are fixed within the selected snapshot. Series scores are derived from game winners, avoiding a redundant score column.

The model uses primary and foreign keys, unique constraints, required fields, defaults, enums, and CHECK constraints. Additional validation queries detect cross-table problems such as ineligible winners and incomplete game lineups. These audits are not automatic triggers.

## Run the database

**Requirements:** MySQL **8.0.16+**, InnoDB, and MySQL Workbench or an equivalent SQL client. Python 3.10+ is needed only for the pipeline and offline checks. No database password is stored in this repository.

1. Open a MySQL connection. For local development, run `sql/00_create_database.sql` once. On a managed course server, use your assigned empty schema instead and replace `lpl_playoffs` consistently in the SQL scripts.
2. Run `sql/00_preflight.sql` and check the version, schema, and permissions.
3. Run `sql/01_create_tables.sql`. It creates five tables and does not overwrite existing tables.
4. Run `sql/02_seed_data.sql` in the same connection. **It deliberately leaves the transaction open.** Stop on any error.
5. Run `sql/03_validate_data.sql` in that connection. A00 must show PASS for all five counts. A01–A08 must each return zero rows; those queries list violations. A09 reports intentional optional NULLs.
6. If all checks pass, execute `COMMIT;`. Otherwise execute `ROLLBACK;` and investigate. Do not run DDL before making this decision: MySQL DDL implicitly commits transactions.
7. After committing, run `sql/04_create_views.sql`, then `sql/05_submission_checks.sql`.
8. Reconnect and repeat the count checks to verify persistence.

The schema in this public package is `lpl_playoffs`. The historical course report names the original Akira schema; it is retained as an academic artifact and is not a connection configuration.

```sql
USE lpl_playoffs;
SELECT * FROM vw_05_SeriesResults ORDER BY Series_Date, Series_ID;
SELECT * FROM vw_06_PlayerAverages
ORDER BY Average_Kills DESC, Games_Played DESC, Player_ID;
```

## Seven analytical views

| View | Question | Expected rows |
|---|---|---:|
| `vw_01_TeamRoster` | Who represents each team? | 41 |
| `vw_02_SeriesGames` | Which games belong to each series? | 49 |
| `vw_03_PlayerGamePerformance` | How did each player perform in each game? | 490 |
| `vw_04_GameCombatSummary` | What were the combat totals per game? | 49 |
| `vw_05_SeriesResults` | Who won each series and by what score? | 12 |
| `vw_06_PlayerAverages` | What are each player's average statistics? | 41 |
| `vw_07_ChampionSummary` | How often was each champion picked and did it win? | 88 |

All seven views join at least two base tables. Views 5–7 join at least three, and multiple views use GROUP BY aggregation. View definitions are in `sql/04_create_views.sql`.

## Reproduce and validate the pipeline

```bash
python -m pip install -r requirements.txt
python scripts/extract_pem.py --offline
python scripts/prepare_data.py
python scripts/verify_sql.py
```

The extractor uses only Python's standard library. The included structured JSON snapshots support offline extraction; full downloaded HTML pages are omitted. To fetch updated pages, run `python scripts/extract_pem.py --refresh`. The parser depends on PEM's page structure, so live extraction may need maintenance. The reviewed twelve-series allowlist remains fixed; this is not an automatic tournament discovery tool.

Extraction writes the original table exports to `data/raw`. Preparation applies the documented conservative metadata policy and writes `data/processed`, the seed SQL, and the data audit. Import the prepared snapshot as a complete set because IDs are local to this export. Do not append it blindly to an existing database.

The verification script parses MySQL SQL and executes an explicitly translated SQLite model. It checks table/view counts, constraints, joins, and cross-table audits, including deliberate invalid records. It **does not substitute for a MySQL integration test** or verify permissions, engine-specific behavior, or server persistence. Results are recorded in `reports/offline_test_report.json`.

## Data quality and limitations

- Core match data covers all 49 games and 490 appearances; each completed game has ten distinct players, five per team.
- Missing optional metadata is represented by NULL, not zero. Six headquarters cities, one birthday, and six debut years are deliberately withheld.
- Vampire has conflicting birthday sources. Debut years are historical research estimates, not certified first-match dates. Geographic bases are not automatically treated as headquarters.
- `Game_Duration` is seconds. Damage share is a percentage from 0 to 100: `25.50` means 25.50 percent.
- Source Game_ID 10 has a team-kill/opponent-death mismatch. Observed values are retained; the cause has not been independently established.
- Cross-season transfers and roster history are outside this model.

See [source notes](docs/SOURCES.md), [Chinese project summary](docs/PROJECT_SUMMARY_ZH.md), and [data audit](reports/data_audit.json).

## Repository layout

```text
sql/                    Ordered MySQL setup, seed, validation, and view scripts
scripts/                Extraction, preparation, and offline verification
scripts/cache/          Structured match snapshots for offline reproduction
data/raw/               Original extracted CSV tables and provenance map
data/processed/         Conservative SQL-ready CSV tables
data/reference/         Public metadata research and field-level source links
docs/                   Design report, ERD, dictionary, rules, and project notes
reports/                Data audit and offline verification results
.github/workflows/      Automated offline validation
```

## Attribution and reuse

Match statistics originate from [PEM.LOL](https://pem.lol/lpl/2026/split-3/matches). Team and player profiles use the public references listed in the research records. This repository is an educational analysis project, with no affiliation to PEM.LOL, Riot Games, or the LPL. Source data and game-related names remain subject to their respective owners' rights. No license for third-party data or assets is granted by this repository. No general software license has been selected; see `NOTICE.md`.

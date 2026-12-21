# LPL 2026 Playoffs Analytics

**Data Engineering, Fearless Draft Strategy and Professional Player Scouting**

[中文](README_CN.md) · [Research reports](#research-reports) · [Getting started](#getting-started) · [Data access](DATA_SOURCES.md)

## Project overview

How often did teams pick a champion **while they still could**? Under Fearless Draft, a champion picked by either side becomes unavailable for the rest of the series. Counting appearances alone obscures how quickly the options change.

This independent extension of a relational database course project reconstructs draft decisions in the 2026 LPL Split 3 main playoffs. It links final roles to pick order, checks SQL results against Python and uses sampled broadcast evidence to examine Knight's performance.

## Key findings

- **Ryze was picked mid 11 times.** Before game bans he was available for 34 team decisions. By the modeled mid pick, just 13 opportunities remained. Conditional selection rose from 32.4% to 84.6%.
- **Mid picks moved later in Game 3.** First-rotation selections fell from 15/24 to 7/24 across the same twelve series. The decline persisted after removing each series in turn. Ryze, Orianna and Akali together accounted for eleven early picks in Game 2 and two in Game 3.
- **Knight led eight mids in mean gold per minute and ranked fourth in damage per minute.** Omitting one series at a time moved his damage rank between second and eighth.
- **A lead could disappear late.** Two of Knight's five matched 15-minute leads ended in defeats despite positive 25-minute readings. One later display was rounded. These observations identify review windows without attributing the outcome to an individual.

## Project at a glance

| Scope | Verified research build |
|---|---|
| Tournament | 8 teams · 12 best-of-five series · 49 games |
| Players | 41 players · 490 player-games · 98 mid appearances |
| Draft | 490 picks · 490 bans · 94 observed champions |
| Opportunity model | 6,269 eligible champion-decision pairs · 21 mid champions |
| MySQL | 12 tables · 12 views · 4 migrations |
| Video review | 11 Knight games · 38 timed checks · 22 late checkpoint slots |

## Dashboard preview

Run the bilingual reading mode locally without downloading match records. The seven interactive pages, including draft replay and Knight scouting, require separately authorized inputs. Interface screenshots and figure exports are withheld pending review.

## Research reports

These are public-facing digests of the latest studies. Full PDFs contain private-review exhibits or row-level observations and remain with the authorized project.

| Study | Main question | Editions |
|---|---|---|
| Mid-Lane Champion Priority and Draft Adaptation Under Fearless Draft | Which picks disappear as a series advances? | [English](reports/Meta_EN.md) · [中文](reports/Meta_CN.md) |
| Knight Performance and Tactical Scouting | When did an income advantage persist? | [English](reports/Knight_EN.md) · [中文](reports/Knight_CN.md) |
| Data Engineering and System Architecture | How can a reviewer reproduce a decision? | [English](reports/System_EN.md) · [中文](reports/System_CN.md) |


## Technical architecture

![Data sources, extraction, validation, database, views, analysis and outputs](assets/architecture/pipeline.svg)

[Current ERD](assets/architecture/ERD.md) · [SQL migrations](sql/migrations) · [Python analysis](research/analysis.py) · [Database verification](research/meta51.py)

## Methodology

1. Match provider game identifiers to the fixed bracket. Verify each final pick against one player and one game. Check map color independently from first selection.
2. At each eventual mid pick, subtract all earlier series picks, current bans and earlier picks from the observed pool. Clear bans between games. Conditional selection divides mid picks by remaining opportunities. Zero exposure is undefined.
3. Compare SQL and pandas across seven result sets. Pair Game 2 and Game 3 within team and series, then omit both sides of a series together for sensitivity checks.
4. Preserve integer readings, rounded strings, conflicting values, camera cuts and games ending before a checkpoint separately. Timed checks include off-camera intervals.

## Getting started

Use Python 3.12 from the repository root. Create a virtual environment and run only the activation line for your shell.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# macOS or Linux
source .venv/bin/activate
```

```sh
python -m pip install -r requirements.txt
python -m pip check
python -m pytest -q
python -m streamlit run app.py
```

Open the local URL printed by Streamlit. Stop with Ctrl+C. The preview and tests require no database credentials or match downloads.

**Optional empty schema.** With MySQL Community Server 8.4 installed, run `python -m research.schema_check "<path-to-mysqld>"`. It creates an isolated temporary database, runs the DDL and migrations, checks object counts and shuts down.

**Authorized full workflow.** In a separate private copy, restore the verified inputs and run `python scripts/replay.py` before running database checks or the full dashboard. Follow the [reproduction guide](DATA_SOURCES.md) for the input manifest, loading, private tests and optional browser checks.

## Limitations

One bracket with repeated opponents cannot identify causal effects. Selection order is reconstructed from slots and final roles. All 49 games record a Cassiopeia ban, with no confirmed mechanism. The exact event hotfix is unknown. Only seven Knight GD@15 readings match across sources. One disputed reading remains unresolved. Exact XP and continuous wave histories are missing. Thirteen of eighteen readable late checkpoints are rounded.

## Data sources and attribution

PEM.LOL supplies match records. Games of Legends and RiftWise inform reconciliation. Riot Data Dragon supplies identifiers. EpicSkillshot broadcasts support manual review. [Sources, access and exclusions](DATA_SOURCES.md) · [Publication checklist](PUBLICATION_CHECKLIST.md) · [Release notes](RELEASE_NOTES_v1.0.0.md)

The original coursework motivated the schema. Subsequent analysis, interface work and documentation were developed independently with AI-assisted implementation and editing. No endorsement by the university, teams or Riot Games is implied.

## Author

**Sheng Huang**<br>
University of Wisconsin–Madison<br>
B.S. in Data Science<br>
[GitHub · will62h](https://github.com/will62h)

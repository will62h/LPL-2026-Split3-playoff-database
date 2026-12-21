# Data sources and reproduction boundary

This package contains original implementation, original analysis and research digests. It grants no rights to third-party material. It is an independent project with no affiliation to or endorsement by Riot Games.

| Source | Role | Material withheld |
|---|---|---|
| [PEM.LOL](https://pem.lol/lpl/2026/split-3/matches) | Match identity, lineups, results, actions and totals | HTML, snapshots, row exports and SQL inserts |
| [Games of Legends](https://gol.gg/tournament/tournament-matchlist/LPL%202026%20Grand%20Finals/) | Tournament scope, patch labels and lane comparisons | Tables and transcriptions |
| [RiftWise](https://riftwise.gg/tournament/lpl-2026-grand-finals) | Map colors, lineups, winner and duration cross-checks | Side review records |
| [Riot Data Dragon](https://developer.riotgames.com/docs/lol) | Champion keys and localized names, catalog 16.17.1 | Catalog files, icons and images |
| [LoL Esports](https://lolesports.com/news/lol-esports-in-2025) and [First Selection](https://lolesports.com/en-GB/news/season-start-2026-lol-esports) | Format and prior-pick constraints | No copied rule documents |
| [EpicSkillshot on YouTube](https://www.youtube.com/@EpicSkillshot) | Manually sampled broadcast evidence | Video, stills, playback index and row-level notes |
| [Patch archive](https://heimerdinger.lol/patches) and [Riot patch notes](https://www.leagueoflegends.com/en-sg/news/game-updates/league-of-legends-patch-26-17-notes/) | Public 26.17 and client 16.17 labels | No event binary or hotfix file |

The prior course project supplied the relational design. Assignment prompts, course submissions, instructor material, original ERD files and biographical enrichment records are excluded. The current ERD was constructed from the schema. Dashboard captures and exported figures are withheld.

## Authorized replay

Work in a separate private copy. A reviewer authorized to use the original frozen inputs must place the 23 files listed in [the SHA-256 manifest](scripts/inputs.json) at their exact relative paths. These are twelve series snapshots, the reviewed match URL list and ten reference files. Obtain them from an authorized custodian subject to provider terms. Public web access does not reproduce the manually adjudicated reference records. No anonymous download is offered.

1. Run the [installation steps](README.md). Use the repository root for every command.
2. Run `python scripts/replay.py`. It rejects missing, changed or extra snapshots, extracts cached matches offline, prepares CSV and seed SQL, validates the seed, rebuilds role and draft data, then exports the analytical and evidence tables. Generated files are private. The public mode needs none of these steps.
3. Run `python -m research.meta51 "<path-to-mysqld>"` to initialize disposable MySQL, load the seed, replay migrations V001–V004, compare SQL results with Python and export the latest draft study. Run `python -m research.check45 "<path-to-mysqld>"` separately to load both evidence tables twice and exercise the read-only dashboard. Each command starts and shuts down its own local instance. Supply the server executable, not the mysql client.
4. Run `python -m streamlit run app.py` for the full interface. Historical and portfolio PDF downloads appear only if the appropriate authorized editions are present in reports/phase25, reports/phase45 or reports/portfolio.
5. For optional browser checks install Google Chrome, then run `python -m pip install -r requirements-browser.txt` and `python scripts/dashboard_browser.py` in the private copy. Do not publish this working directory.

For a persistent evidence reader, apply the schema only in a new private database. The generated seed leaves a transaction open. Run validation in the same session and commit only after checks pass. Use a separate migration account. See [.env.example](.env.example) for process variables. A reader needs SELECT only on KnightCheckpoint and KnightObservation after the authorized loader has populated them. The program does not load a dotenv file automatically.

## Evidence limits

The same upstream feed can reach multiple sites. Matching records improve consistency without proving independence. A visible K abbreviation remains a string. Hidden frames, ended games, incompatible readings and absent XP are distinct. Replacing the inputs requires a new identity map, new reference checks and a new analysis version.

## Secondary metadata provenance

The private metadata register records candidate references from the following domains. Optional background information was screened separately and does not enter draft opportunity rates. Listing a domain does not establish accuracy, permission or acceptance of every field. The original register retains individual record URLs.

3g.ali213.net, bkso.baidu.com, en.wikipedia.org, escharts.com, esportsinsider.com, ir.nipg.com, jdgaming.com, liquipedia.net, lol.fandom.com, lolguru.com, news.zhibo8.com, nip.gl, pressthegame.com, sg.linkedin.com, wiki.biligame.com, www.cbinsights.com, www.chess.com, www.cnpp.cn, www.corsair.com, www.esportsearnings.com, www.lolesporthub.com, www.ttplus.cn, www.xaipe.edu.cn, zh.wikipedia.org.


## Historical versions

Earlier commits predate the current data boundary and may contain third-party records or coursework. This release does not grant redistribution rights for those files. Historical private tests containing individual match assertions are excluded.

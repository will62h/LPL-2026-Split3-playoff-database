"""Rebuild prepared CSV/INSERT files without modifying any original input."""
import csv
import json
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'sql'
RAW = ROOT / 'data/raw'
REFERENCE = ROOT / 'data/reference/research_records.json'
TABLES = {'teams': 'Team', 'players': 'Player', 'series': 'Series', 'games': 'Game', 'player_game_stats': 'PlayerGameStats'}


def read(name):
    with (RAW / (name + '.csv')).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


def need(value, message):
    if not value:
        raise ValueError(message)


def sql_value(value):
    if value is None or value == '':
        return 'NULL'
    # NO backslash-escaped literals; generated values have no backslashes.
    need('\\' not in str(value), 'Unexpected backslash in SQL literal')
    return "'" + str(value).replace("'", "''") + "'"


def main():
    data = {name: read(name) for name in TABLES}
    ref = json.loads(REFERENCE.read_text(encoding='utf-8'))
    team_ref = {str(r[0]): r for r in ref['teams']}
    player_ref = {str(r[0]): r for r in ref['players']}
    need(set(team_ref) == {r['Team_ID'] for r in data['teams'][1]}, 'Team reference ID coverage')
    need(set(player_ref) == {r['Player_ID'] for r in data['players'][1]}, 'Player reference ID coverage')
    # Keep only actual headquarters/official club address evidence in SQL.
    # The other reference entries are geographical bases/candidates, not confirmed HQs.
    approved_hq = {'3': 'Shanghai', '4': 'Beijing'}
    # The reference Excel deliberately records earliest roster history, including
    # trainees/amateur squads/unplayed substitutes. These six entries do not
    # establish first professional competitive play under the data dictionary.
    withheld_debut = {'4', '7', '13', '15', '21', '32'}
    changes = []
    for r in data['teams'][1]:
        meta = team_ref[r['Team_ID']]
        r['Team_FoundedYear'] = str(meta[3])
        r['Team_HeadquartersCity'] = approved_hq.get(r['Team_ID'], '')
        changes.append({'table': 'Team', 'id': r['Team_ID'], 'founded_year': meta[3],
                        'headquarters_sql': r['Team_HeadquartersCity'] or None,
                        'reference_city': meta[4], 'source_status': meta[5],
                        'note': meta[9], 'sources': [meta[7], meta[8]]})
    for r in data['players'][1]:
        meta = player_ref[r['Player_ID']]
        r['Player_BirthDate'] = meta[1] or ''
        r['Player_Nationality'] = meta[2]
        r['Player_DebutYear'] = '' if r['Player_ID'] in withheld_debut else str(meta[3])
        changes.append({'table': 'Player', 'id': r['Player_ID'], 'birthdate_sql': meta[1],
                        'debut_year_sql': r['Player_DebutYear'] or None,
                        'reference_earliest_roster_year': meta[3], 'first_record': meta[4],
                        'record_type': meta[5], 'note': meta[9], 'sources': [meta[6], meta[7], meta[8]]})

    teams = {r['Team_ID']: r for r in data['teams'][1]}
    players = {r['Player_ID']: r for r in data['players'][1]}
    series = {r['Series_ID']: r for r in data['series'][1]}
    games = {r['Game_ID']: r for r in data['games'][1]}
    stats = data['player_game_stats'][1]
    expected = {'teams': 8, 'players': 41, 'series': 12, 'games': 49, 'player_game_stats': 490}
    need({k: len(v[1]) for k, v in data.items()} == expected, 'Unexpected row counts')
    need(len({(r['PlayerGameStats_PlayerID'], r['PlayerGameStats_GameID']) for r in stats}) == 490, 'Duplicate linking key')
    need(len({(r['Game_SeriesID'], r['Game_Number']) for r in games.values()}) == 49, 'Duplicate series/game number')
    need(all(p['Player_TeamID'] in teams for p in players.values()), 'Player foreign key')
    need(all(g['Game_SeriesID'] in series for g in games.values()), 'Game foreign key')
    need(all(r['PlayerGameStats_PlayerID'] in players and r['PlayerGameStats_GameID'] in games for r in stats), 'Stats foreign key')

    with (RAW / 'source_map.csv').open(encoding='utf-8-sig', newline='') as f:
        mapping = {r['Game_ID']: r for r in csv.DictReader(f)}
    need(set(mapping) == set(games), 'Source map game coverage')
    source_games = {}
    for path in (ROOT / 'scripts/cache').glob('*.json'):
        match = json.loads(path.read_text(encoding='utf-8'))
        for game in match['games']:
            need(game['game_id'] not in source_games, 'Duplicate source game')
            source_games[game['game_id']] = game
    need(len(source_games) == 49, 'Cached game coverage')
    advisory = []
    for g in games.values():
        s = series[g['Game_SeriesID']]
        need(g['Game_WinnerTeamID'] in {s['Series_Team1ID'], s['Series_Team2ID']}, 'Ineligible game winner')
        rs = [r for r in stats if r['PlayerGameStats_GameID'] == g['Game_ID']]
        team_groups = defaultdict(list)
        for r in rs:
            p = players[r['PlayerGameStats_PlayerID']]
            need(p['Player_TeamID'] in {s['Series_Team1ID'], s['Series_Team2ID']}, 'Out-of-series player')
            need(all(r['PlayerGameStats_' + x] != '' and int(r['PlayerGameStats_' + x]) >= 0 for x in ('Kills', 'Deaths', 'Assists', 'CS')), 'Incomplete mandatory stat')
            need(bool(r['PlayerGameStats_ChampionPlayed']), 'Missing champion')
            team_groups[p['Player_TeamID']].append(r)
        need(len(rs) == 10 and len(team_groups) == 2 and all(len(v) == 5 for v in team_groups.values()), 'Wrong roster count')
        need(all({players[r['PlayerGameStats_PlayerID']]['Player_Position'] for r in rs} == {'TOP', 'JUNGLE', 'MID', 'ADC', 'SUPPORT'} for rs in team_groups.values()), 'Wrong game roles')
        sg = source_games[mapping[g['Game_ID']]['source_game_id']]
        need(int(g['Game_Duration']) == sg['duration_seconds'], 'Duration differs from raw source')
        source_people = {p['name']: (t, p) for t in sg['teams'] for p in t['players']}
        for r in rs:
            p = players[r['PlayerGameStats_PlayerID']]
            st, sp = source_people[p['Player_Name']]
            need(teams[p['Player_TeamID']]['Team_Name'] == st['team']['name'], 'Source team mismatch')
            for target, key in [('ChampionPlayed', 'champion'), ('Kills', 'kills'), ('Deaths', 'deaths'), ('Assists', 'assists'), ('CS', 'cs')]:
                need(str(r['PlayerGameStats_' + target]) == str(sp[key]), 'Stat differs from raw source')
            denom = sum(x['damage'] for x in st['players'])
            share = (Decimal(sp['damage']) * 100 / Decimal(denom)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)
            need(share == Decimal(r['PlayerGameStats_DamageSharePct']), 'Damage share mismatch')
            need((p['Player_TeamID'] == g['Game_WinnerTeamID']) == st['is_winner'], 'Source game winner mismatch')
        for tid, rows in team_groups.items():
            need(abs(sum(Decimal(r['PlayerGameStats_DamageSharePct']) for r in rows) - 100) <= Decimal('.03'), 'Damage share total')
            opponent = next(v for k, v in team_groups.items() if k != tid)
            kills = sum(int(r['PlayerGameStats_Kills']) for r in rows)
            deaths = sum(int(r['PlayerGameStats_Deaths']) for r in opponent)
            if kills != deaths:
                advisory.append({'Game_ID': g['Game_ID'], 'team_id': tid, 'team_kills': kills,
                                 'opponent_deaths': deaths, 'source': mapping[g['Game_ID']]['match_url'],
                                 'action': 'Preserve source values. Cause not independently confirmed; equality is not enforced.'})
    for s in series.values():
        gs = sorted([g for g in games.values() if g['Game_SeriesID'] == s['Series_ID']], key=lambda g: int(g['Game_Number']))
        need(3 <= len(gs) <= 5 and [int(g['Game_Number']) for g in gs] == list(range(1, len(gs)+1)), 'BO5 length/numbering')
        wins = Counter(g['Game_WinnerTeamID'] for g in gs)
        need(wins[s['Series_WinnerTeamID']] == 3 and max(wins.values()) == 3, 'BO5 winner')
        need(max(Counter(g['Game_WinnerTeamID'] for g in gs[:-1]).values()) < 3, 'Game after clinching')

    prepared = ROOT / 'data/processed'
    prepared.mkdir(exist_ok=True)
    sql = ['-- Historical dataset for lpl_playoffs; stable local IDs match all five CSV files.',
           '-- Original PEM CSVs are unchanged. Optional enrichment is documented in data_audit.json.',
           '-- Run the ENTIRE file once in the SAME Workbench connection.',
           '-- If any statement errors, STOP and execute ROLLBACK; do not continue to COMMIT.',
           'USE `lpl_playoffs`;', 'SET NAMES utf8mb4;', 'START TRANSACTION;', '']
    for filename, table in TABLES.items():
        fields, rows = data[filename]
        with (prepared / (filename + '.csv')).open('w', encoding='utf-8-sig', newline='') as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)
        cols = ', '.join('`' + f + '`' for f in fields)
        sql.append(f'INSERT INTO `{table}` ({cols}) VALUES')
        for i, row in enumerate(rows):
            literals = []
            for field in fields:
                value = row[field]
                is_number = field.endswith(('ID', 'Year', 'IsActive', 'Number', 'Duration', 'Kills', 'Deaths', 'Assists', 'CS', 'DamageSharePct'))
                if value != '' and is_number:
                    Decimal(str(value))  # reject nonnumeric literals
                    literals.append(str(value))
                else:
                    literals.append(sql_value(value))
            sql.append('    (' + ', '.join(literals) + (');' if i == len(rows)-1 else '),'))
        sql.append('')
    sql += ['-- Transaction remains OPEN deliberately.',
            '-- Next run 03_validate_data.sql in this SAME connection.',
            '-- When counts pass and A01-A08 are empty, execute COMMIT;',
            '-- On any error/failing check, execute ROLLBACK; instead.', '']
    (OUT / '02_seed_data.sql').write_text('\n'.join(sql), encoding='utf-8')
    queries = (OUT / '04_create_views.sql').read_text(encoding='utf-8')
    (ROOT / 'docs/LIS464_query_Huang.txt').write_text(queries, encoding='utf-8')
    missing = {}
    for name, columns in [('teams', ['Team_FoundedYear','Team_HeadquartersCity']), ('players', ['Player_BirthDate','Player_Nationality','Player_DebutYear'])]:
        for col in columns:
            missing[col] = sum(r[col] == '' for r in data[name][1])
    report = {'database': 'lpl_playoffs', 'scope': 'LPL 2026 Split 3 main playoffs, 2026-08-29..2026-09-13; excludes Knights Road',
              'counts': expected, 'mandatory_match_data_complete': True, 'optional_biography_complete': False,
              'source_comparisons': '49 games / 490 player appearances checked against cached PEM games JSON',
              'optional_null_counts': missing, 'withheld_debut_player_ids': sorted(map(int, withheld_debut)),
              'non_key_attribute_counts': {'Team': 5, 'Player': 5, 'Series': 2, 'Game': 3, 'PlayerGameStats': 6},
              'team_minimum_exception': 'Only eight real playoff teams exist; keep eight and explain the real-case exception allowed by the requirement.',
              'advisory_source_observations': advisory, 'enrichment_provenance': changes,
              'server_execution': 'Not connected to Akira. Must run and verify there before submission.'}
    (ROOT / 'reports/data_audit.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: report[k] for k in ['counts', 'optional_null_counts', 'advisory_source_observations']}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

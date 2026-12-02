"""Offline checks only: MySQL parsing plus a translated SQLite execution model.

This does NOT claim execution on MySQL/Akira, nor test MySQL grants, DESCRIBE,
indexes, ENUM storage, AUTO_INCREMENT, collation, or server CHECK support.
"""
import csv
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / 'sql'
import sqlglot
from sqlglot import exp


def parsed(filename):
    return [s for s in sqlglot.parse((HERE / filename).read_text(encoding='utf-8'), read='mysql') if s and not isinstance(s, exp.Semicolon)]


def sqlite_model(create):
    stmt = create.copy()
    stmt.set('properties', None)
    if stmt.args.get('security'):
        stmt.set('security', None)
    if stmt.args.get('kind') == 'TABLE':
        schema = stmt.this
        schema.set('expressions', [x for x in schema.expressions if not isinstance(x, exp.IndexColumnConstraint)])
        for column in schema.find_all(exp.ColumnDef):
            column.set('constraints', [c for c in column.args.get('constraints', []) if not isinstance(c.args.get('kind'), exp.AutoIncrementColumnConstraint)])
            kind = column.args.get('kind')
            if kind and kind.this == exp.DataType.Type.ENUM:
                column.set('kind', exp.DataType.build('TEXT'))
    return stmt.sql(dialect='sqlite')


def main():
    parsed_counts = {}
    for filename in ['00_preflight.sql','01_create_tables.sql','02_seed_data.sql','03_validate_data.sql','04_create_views.sql','05_submission_checks.sql']:
        statements = parsed(filename)
        assert not any(isinstance(x, exp.Command) for x in statements), f'Unparsed command: {filename}'
        parsed_counts[filename] = len(statements)
    ddl = [x for x in parsed('01_create_tables.sql') if isinstance(x, exp.Create)]
    views = [x for x in parsed('04_create_views.sql') if isinstance(x, exp.Create)]
    assert len(ddl) == 5 and len(views) == 7
    assert sum(len(list(x.find_all(exp.ForeignKey))) for x in ddl) == 8
    assert sum(len(list(x.find_all(exp.PrimaryKey))) for x in ddl) == 5
    assert sum(1 for x in ddl for c in x.this.expressions if isinstance(c, exp.ColumnDef)) == 33
    assert sum(len(list(x.find_all(exp.AutoIncrementColumnConstraint))) for x in ddl) == 4
    view_base_tables = {x.this.name: sorted({t.name for t in x.expression.find_all(exp.Table)}) for x in views}
    assert sum(len(t) >= 2 for t in view_base_tables.values()) >= 4
    assert any(len(t) >= 3 for t in view_base_tables.values())
    assert any(list(x.find_all(exp.Group)) for x in views)

    db = sqlite3.connect(':memory:')
    db.execute('PRAGMA foreign_keys=ON')
    db.create_function('YEAR', 1, lambda value: int(str(value)[:4]) if value is not None else None, deterministic=True)
    for stmt in ddl:
        db.execute(sqlite_model(stmt))
    inserts = [x for x in parsed('02_seed_data.sql') if isinstance(x, exp.Insert)]
    assert len(inserts) == 5
    for stmt in inserts:
        db.execute(stmt.sql(dialect='sqlite'))
    for stmt in views:
        db.execute(sqlite_model(stmt))
    assert not db.execute('PRAGMA foreign_key_check').fetchall()
    counts = {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in ['Team','Player','Series','Game','PlayerGameStats']}
    assert list(counts.values()) == [8,41,12,49,490]
    validation = [x for x in parsed('03_validate_data.sql') if isinstance(x, (exp.Select,exp.Union))]
    assert len(validation) == 10
    results = [db.execute(x.sql(dialect='sqlite')).fetchall() for x in validation]
    assert all(row[-1].startswith('PASS') for row in results[0])
    assert all(not rows for rows in results[1:9]), 'Integrity audit returned violations'
    view_counts = {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in view_base_tables}
    assert view_counts['vw_01_TeamRoster'] == 41
    assert view_counts['vw_02_SeriesGames'] == 49
    assert view_counts['vw_03_PlayerGamePerformance'] == 490
    assert view_counts['vw_04_GameCombatSummary'] == 49
    assert view_counts['vw_05_SeriesResults'] == 12
    assert view_counts['vw_06_PlayerAverages'] == 41
    assert db.execute('SELECT SUM(Picks), SUM(Wins) FROM vw_07_ChampionSummary').fetchone() == (490,245)
    # Independent checks against CSV and a known finals series, not just row counts.
    final = db.execute("SELECT Team1,Team2,Series_Score,Series_Winner FROM vw_05_SeriesResults WHERE Series_ID=12").fetchone()
    assert final == ('Bilibili Gaming',"Anyone's Legend",'1-3',"Anyone's Legend"), final
    knight = db.execute("SELECT SUM(Kills),SUM(Deaths),SUM(Assists) FROM vw_03_PlayerGamePerformance WHERE Player_Name='Knight' AND Game_ID>=46").fetchone()
    assert knight == (14,11,12), knight
    with (ROOT / 'data/processed/player_game_stats.csv').open(encoding='utf-8-sig',newline='') as f:
        raw = list(csv.DictReader(f))
    assert db.execute('SELECT SUM(Total_Kills) FROM vw_04_GameCombatSummary').fetchone()[0] == sum(int(x['PlayerGameStats_Kills']) for x in raw)

    # Each rejected statement is tested in an isolated savepoint.
    rejected = []
    cases = {
        'orphan player FK': "INSERT INTO Player (Player_ID,Player_Name,Player_Position,Player_TeamID) VALUES(1001,'test','MID',9999)",
        'duplicate linking PK': 'INSERT INTO PlayerGameStats SELECT * FROM PlayerGameStats LIMIT 1',
        'duplicate series/game number': "INSERT INTO Game (Game_ID,Game_SeriesID,Game_Number) SELECT 1001,Game_SeriesID,Game_Number FROM Game LIMIT 1",
        'invalid boolean': 'UPDATE Team SET Team_IsActive=2 WHERE Team_ID=1',
        'same series teams': 'UPDATE Series SET Series_Team2ID=Series_Team1ID WHERE Series_ID=1',
        'series winner not participant': 'UPDATE Series SET Series_WinnerTeamID=1 WHERE Series_ID=1',
        'completed game without duration': 'UPDATE Game SET Game_Duration=NULL WHERE Game_ID=1',
        'negative kills': 'UPDATE PlayerGameStats SET PlayerGameStats_Kills=-1 WHERE PlayerGameStats_GameID=1',
        'damage share above 100': 'UPDATE PlayerGameStats SET PlayerGameStats_DamageSharePct=101 WHERE PlayerGameStats_GameID=1',
        'invalid position': "UPDATE Player SET Player_Position='COACH' WHERE Player_ID=1",
    }
    for label, sql in cases.items():
        db.execute('SAVEPOINT bad')
        try:
            db.execute(sql)
        except sqlite3.IntegrityError:
            rejected.append(label)
        else:
            raise AssertionError('Invalid data accepted: ' + label)
        finally:
            db.execute('ROLLBACK TO bad')
            db.execute('RELEASE bad')

    # Cross-table rules are diagnostics, not falsely advertised FK enforcement.
    audit_mutations = [
        ('ineligible game winner', 'UPDATE Game SET Game_WinnerTeamID=1 WHERE Game_ID=1', 1),
        ('missing appearance', 'DELETE FROM PlayerGameStats WHERE PlayerGameStats_GameID=1 AND PlayerGameStats_PlayerID=(SELECT MIN(PlayerGameStats_PlayerID) FROM PlayerGameStats WHERE PlayerGameStats_GameID=1)', 3),
        ('incomplete basic stat', 'UPDATE PlayerGameStats SET PlayerGameStats_CS=NULL WHERE PlayerGameStats_GameID=1', 4),
        ('contradictory BO5 winner', 'UPDATE Series SET Series_WinnerTeamID=8 WHERE Series_ID=1', 5),
    ]
    detected = []
    for label, sql, index in audit_mutations:
        db.execute('SAVEPOINT mutation')
        db.execute(sql)
        assert db.execute(validation[index].sql(dialect='sqlite')).fetchall(), label
        db.execute('ROLLBACK TO mutation')
        db.execute('RELEASE mutation')
        detected.append(label)
    assert all(not db.execute(v.sql(dialect='sqlite')).fetchall() for v in validation[1:9])
    report = {'mysql_parser': f'sqlglot {sqlglot.__version__}', 'parsed_statement_counts': parsed_counts,
              'offline_execution_engine': 'SQLite after explicit MySQL-to-SQLite translation; not a MySQL server test',
              'table_counts': counts, 'view_counts': view_counts, 'view_base_tables': view_base_tables,
              'integrity_audits': 'A01-A08 all zero rows', 'constraint_negative_tests_rejected': rejected,
              'cross_table_mutation_tests_detected': detected,
              'independent_checks': {'finals_score': list(final), 'finals_Knight_KDA': list(knight), 'champion_pick_win_totals': [490,245]},
              'akira_executed': False,
              'limitations': 'MySQL grants, engine-specific CHECK/FK/index behavior, AUTO_INCREMENT, ENUM storage, collation, and server persistence must be verified on Akira.'}
    (ROOT / 'reports/offline_test_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()

"""Optional transaction on a dedicated DB-API connection. No secrets on disk."""
from decimal import Decimal
from research.phase1 import FIELDS, inputs, require, stage


def canonical(row):
    return tuple(None if v is None else str(Decimal(str(v)).normalize())
                 if isinstance(v,(float,Decimal)) else str(v) for v in row)


def load(db, marker='%s'):
    tables, issues = stage(inputs())
    require(not issues, f'Quarantine: {issues}')
    cur = db.cursor()
    try:
        for name, rows in tables.items():
            columns = ','.join(FIELDS[name].split())
            query = f'SELECT {columns} FROM {name}'
            cur.execute(query)
            if not cur.fetchall():
                params = ','.join([marker]*len(rows[0]))
                cur.executemany(f'INSERT INTO {name} ({columns}) VALUES ({params})',rows)
            cur.execute(query)
            require({canonical(r) for r in cur.fetchall()}=={canonical(r) for r in rows},
                    f'{name} differs from source. Refusing replacement.')
        cur.execute("""SELECT COUNT(*) FROM P1Action a
          JOIN P1Champion c ON c.champion_id=a.champion_id
          JOIN PlayerGameStats p ON p.PlayerGameStats_GameID=a.game_id
            AND p.PlayerGameStats_PlayerID=a.player_id
          JOIN Player u ON u.Player_ID=a.player_id
          WHERE p.PlayerGameStats_ChampionPlayed=c.champion_name AND u.Player_TeamID=a.team_id""")
        require(cur.fetchone()[0]==490, 'target seed mismatch')
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        cur.close()


if __name__=='__main__':
    import getpass
    import argparse
    import mysql.connector
    parser = argparse.ArgumentParser()
    parser.add_argument('--user',required=True)
    parser.add_argument('--database',required=True)
    args = parser.parse_args()
    connection = mysql.connector.connect(host='127.0.0.1',user=args.user,database=args.database,
                                         password=getpass.getpass(),autocommit=False)
    try:
        load(connection)
    finally:
        connection.close()

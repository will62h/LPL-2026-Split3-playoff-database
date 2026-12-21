"""Replay in a new, loopback-only MySQL server. No existing service is touched."""
import json
from pathlib import Path
import sys
import os
import secrets
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from research.mysql_check import execute,run
from research.phase45 import sync,build,OUT,check


def verify(db):
    build()
    for f in ['00_create_database.sql','01_create_tables.sql','02_seed_data.sql']:
        execute(db,f)
    for _ in range(2):
        execute(db,'migrations/V004__knight.sql')
        sync(db,True)
    c,e=sync(db)
    with db.cursor() as cur:
        cur.execute('SELECT COUNT(*) FROM PlayerGameStats')
        check(cur.fetchone()[0]==490,'baseline')
        password=secrets.token_hex(24)
        cur.execute("CREATE USER 'hud_reader'@'127.0.0.1' IDENTIFIED BY %s",(password,))
        for table in ('KnightObservation','KnightCheckpoint'):
            cur.execute(f"GRANT SELECT ON lpl_playoffs.{table} TO 'hud_reader'@'127.0.0.1'")
    with patch.dict(os.environ, LPL_MYSQL_USER='hud_reader',LPL_MYSQL_PASSWORD=password,
                    LPL_USE_MYSQL='1',LPL_MYSQL_HOST='127.0.0.1',LPL_MYSQL_PORT=str(db.server_port)):
        a=AppTest.from_file(str(Path('app.py').resolve()),default_timeout=40).run()
        a.radio[0].set_value(a.radio[0].options[6]).run()
        for en in (False,True):
            a.toggle[0].set_value(en).run()
            check(not a.exception and not a.error and len(a.dataframe[3].value)==22,'SQL dashboard')
            check(('Gold gap' if en else '经济差') in a.dataframe[3].value,'dashboard language')
    result=dict(mysql=db.server_info,passes=2,baseline=490,checkpoints=len(c),events=len(e),
                integer=int(c.gd.count()),dashboard=['zh','en'],
                xpd=int(c.xpd.count()),readback='all columns equal')
    (OUT/'mysql.json').write_text(json.dumps(result,indent=2)+'\n')
    print(result)


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(),verify)

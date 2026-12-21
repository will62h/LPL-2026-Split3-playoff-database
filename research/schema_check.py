"""Check all database objects on a disposable server with no seed data."""
from pathlib import Path
import sys
from research.mysql_check import run,execute

def verify(db):
    for f in ['00_create_database.sql','01_create_tables.sql','04_create_views.sql']:
        execute(db,f)
    for f in sorted(Path('sql/migrations').glob('V*.sql')):
        execute(db,str(f.relative_to('sql')))
    with db.cursor() as cur:
        cur.execute("SELECT table_type,COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() GROUP BY table_type")
        counts=dict(cur.fetchall())
        if counts!={'BASE TABLE':12,'VIEW':12}:
            raise ValueError(counts)
        cur.execute('SELECT COUNT(*) FROM v2_opportunities')
        if cur.fetchone()[0]!=0:
            raise ValueError('Expected an empty database')
        print(counts)
if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(strict=True),verify)

"""Run a disposable MySQL instance. Never contacts an existing database."""
import json
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import mysql.connector
from research.load_phase1 import load
from research.phase1 import require


def execute(db, filename):
    text = Path('sql',filename).read_text(encoding='utf-8-sig')
    cur = db.cursor()
    for stmt in '\n'.join(line for line in text.splitlines() if not line.lstrip().startswith('--')).split(';'):
        if stmt.strip():
            cur.execute(stmt)
            if cur.with_rows:
                cur.fetchall()
    cur.close()


def validate(db):
    for f in ['00_create_database.sql','01_create_tables.sql','02_seed_data.sql',
              '04_create_views.sql','migrations/V001__mid.sql','migrations/V002__draft.sql']:
        execute(db,f)
    load(db)
    load(db)
    c = db.cursor()
    info = {'mysql':db.server_info,'load_passes':2}
    for name,expected in [('Team',8),('Player',41),('Series',12),('Game',49),
                          ('PlayerGameStats',490),('P1Action',980),('vw_research_mid',98)]:
        c.execute(f'SELECT COUNT(*) FROM {name}')
        info[name] = c.fetchone()[0]
        require(info[name]==expected,name)
    print(info,flush=True)
    for q,err in [("UPDATE P1Action SET modeled_step=21 WHERE game_id=1 AND modeled_step=1",3819),
                  ("UPDATE P1Action SET champion_id='unknown' WHERE game_id=1 AND modeled_step=1",1452)]:
        try:
            c.execute(q)
        except mysql.connector.Error as exc:
            require(exc.errno==err,str(exc))
        else:
            raise ValueError('constraint not enforced')
        finally:
            db.rollback()
    info['constraints'] = ['CHECK','FK']
    if Path('sql/migrations/V003__analysis.sql').exists():
        execute(db,'migrations/V003__analysis.sql')
        execute(db,'phase2.sql')
        from research.analysis import verify
        info['checks'] = verify(db)
        Path('reports/phase2/mysql.json').write_text(json.dumps(info,indent=2)+'\n')
        print(info['checks'])


def run(exe,check_database=validate):
    with tempfile.TemporaryDirectory() as root:
        root = Path(root)
        args = [str(exe),'--no-defaults',f'--basedir={exe.parent.parent}',
                f'--datadir={root / "db"}','--secure-file-priv=NULL','--skip-log-bin','--console']
        subprocess.run(args+['--initialize-insecure'],check=True)
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0))
            port = sock.getsockname()[1]
        password = secrets.token_hex(24)
        init = root/'init.sql'
        init.write_text(f"ALTER USER 'root'@'localhost' IDENTIFIED BY '{password}';\n")
        proc = subprocess.Popen(args+['--mysqlx=OFF','--bind-address=127.0.0.1',
                                      f'--port={port}',f'--init-file={init}'])
        try:
            for _ in range(120):
                if proc.poll() is not None:
                    raise RuntimeError('MySQL startup failed')
                try:
                    db = mysql.connector.connect(host='127.0.0.1',port=port,user='root',
                                                 password=password,connection_timeout=2)
                    break
                except mysql.connector.Error:
                    time.sleep(.25)
            else:
                raise RuntimeError('MySQL connection failed')
            try:
                check_database(db)
            finally:
                db.cursor().execute('SHUTDOWN')
                db.close()
                proc.wait(timeout=30)
        finally:
            if proc.poll() is None:
                proc.terminate()
                proc.wait()


if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())

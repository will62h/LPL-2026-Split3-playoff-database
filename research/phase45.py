"""Validate manually transcribed HUD readings, then publish identical SQL/CSV rows."""
from pathlib import Path
import re
import os
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'reports/phase45'
REF = ROOT/'data/reference'
TABLES = ('KnightCheckpoint','KnightObservation')


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def seconds(value):
    check(re.fullmatch(r'[0-5]\d:[0-5]\d',str(value)), 'clock')
    return int(value[:2])*60 + int(value[-2:])


def evidence():
    k = pd.read_csv(ROOT/'reports/phase4/knight.csv').set_index('game')
    games = pd.read_csv(ROOT/'data/processed/games.csv').set_index('Game_ID')
    stats = pd.read_csv(ROOT/'data/processed/player_game_stats.csv')
    stats.columns = stats.columns.str.replace('PlayerGameStats_', '', regex=False)
    stats = stats.set_index(['GameID','PlayerID'])
    c = pd.read_csv(REF/'late45.csv').rename(columns={'video':'playback','minute':'minute_mark','status':'quality'})
    e = pd.read_csv(REF/'events45.csv').rename(columns={'video':'playback','clock':'game_clock'})
    check(len(k)==11 and k.player_id.eq(22).all() and k.url.nunique()==11,'identity')
    check(len(c)==22 and set(zip(c.game,c.minute_mark))=={(g,t) for g in k.index for t in (20,25)},'coverage')
    check(set(e.game)==set(k.index) and not e.duplicated(['game','game_clock','kind']).any(),'events')
    check(e.notna().all().all(),'event content')
    c['gd'] = pd.NA
    c['xpd'] = pd.NA
    for i,r in c.iterrows():
        g = r.game
        ended = games.at[g,'Game_Duration']<r.minute_mark*60
        check(ended==(r.quality=='ended') and ended==pd.isna(r.playback),'duration')
        if r.quality in ('integer','rounded'):
            pattern = r'[+-]\d+' if r.quality=='integer' else r'[+-]\d+\.\dK'
            check(re.fullmatch(pattern,str(r.hud)), 'precision')
            if r.quality=='integer':
                c.at[i,'gd']=int(r.hud)
            for pid,cs in [(22,r.knight_cs),(21 if k.at[g,'player_opp']=='Karis' else 28,r.other_cs)]:
                check(0<=cs<=stats.at[(g,pid),'CS'] and cs==int(cs),'CS bounds')
        else:
            check(r.quality in ('ended','combat','replay') and r[['knight_cs','other_cs','hud']].isna().all(),'unsupported values')
    for _,rows in c.sort_values('minute_mark').groupby('game'):
        for col in ['knight_cs','other_cs']:
            check(rows[col].dropna().is_monotonic_increasing,'CS order')
    for r in e.itertuples():
        check(seconds(r.game_clock)<=games.at[r.game,'Game_Duration'],'event beyond end')
    for df in (c,e):
        df.insert(1,'player_id',22)
        df['link']=[k.at[g,'url']+'&t='+str(seconds(v))+'s' if pd.notna(v) else None
                    for g,v in zip(df.game,df.playback)]
    for col in ['knight_cs','other_cs','gd','xpd']:
        c[col]=c[col].astype('Int64')
    return c,e


def build():
    c,e = evidence()
    OUT.mkdir(exist_ok=True)
    for frame,name in [(c,'checkpoints'),(e,'events')]:
        frame.to_csv(OUT/(name+'.csv'),index=False,lineterminator='\n')
    return c,e


def connect():
    import mysql.connector
    return mysql.connector.connect(host=os.getenv('LPL_MYSQL_HOST','127.0.0.1'),
        port=int(os.getenv('LPL_MYSQL_PORT','3306')),user=os.environ['LPL_MYSQL_USER'],
        password=os.environ['LPL_MYSQL_PASSWORD'],database='lpl_playoffs',connection_timeout=4)


def sync(db,write=False):
    # Existing rows must match exactly. Never replace a competing observation.
    results=[]
    with db.cursor() as cur:
        for table,frame in zip(TABLES,evidence()):
            columns=','.join(frame.columns)
            query=f'SELECT {columns} FROM {table}'
            cur.execute(query)
            before=set(cur.fetchall())
            expected=set(frame.astype(object).where(frame.notna(),None).itertuples(index=False,name=None))
            check(before<=expected,'unexpected or changed SQL row in '+table)
            if write and expected-before:
                cur.executemany(f"INSERT INTO {table} ({columns}) VALUES ({','.join(['%s']*len(frame.columns))})",list(expected-before))
            cur.execute(query+' ORDER BY 1,3')
            rows=cur.fetchall()
            check(set(rows)==expected,'SQL mismatch in '+table)
            results.append(pd.DataFrame(rows,columns=frame.columns))
    if write:
        db.commit()
    return results


def database(write=False):
    db=connect()
    try:
        return sync(db,write)
    finally:
        db.close()


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--load',action='store_true',help='Load after applying migration V004')
    args=parser.parse_args()
    build()
    if args.load:
        database(True)

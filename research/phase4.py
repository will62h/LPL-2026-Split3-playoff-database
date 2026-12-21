"""Offline evidence reconciliation. Never replace the baseline or infer XP."""
from pathlib import Path
import pandas as pd
from research.analysis import assemble

REF = Path('data/reference')
OUT = Path('reports/phase4')
ROLES = dict(TOP='Top', JUNGLE='Jungle', MID='Mid', ADC='Bot', SUPPORT='Support')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def reconcile(a, b, frames):
    a = a.copy()
    b = b.copy()
    require(len(a)==490 and a.game.nunique()==49, 'baseline')
    for table in (a,b):
        table['key'] = table.player.str.casefold()
        require(not table.duplicated(['game','key']).any(), 'duplicate player')
    require(b.groupby('game').size().eq(10).all() and
            b[['game','gol_id']].drop_duplicates().nunique().eq(b.game.nunique()).all(), 'mapping')
    b['role'] = b.position.map(ROLES)
    require(b.gd15.notna().all() and b.groupby(['game','role']).gd15.sum().eq(0).all(), 'asymmetry')
    cols = ['game','key','role','kills','deaths','assists','CS','gold_earned']
    b = b.rename(columns={'cs':'CS','gold':'gold_earned','gd15':'provider_gd15'})
    m = a.merge(b[cols+['gol_id','provider_gd15']],on=cols,how='left',validate='1:1')
    require(m.gol_id.count()==len(b), 'box score mismatch')
    m['source'] = m.gol_id.map(lambda i:f'https://gol.gg/game/stats/{int(i)}/page-fullstats/',na_action='ignore')
    m['gd15_status'] = m.provider_gd15.map(lambda v:'missing' if pd.isna(v) else 'single_source')
    for c in ['gd10','gd15','csd10','csd15','xpd10','xpd15']:
        m[c] = pd.Series(pd.NA,index=m.index,dtype='Int64')
    seen = set()
    for f in frames.itertuples():
        if f.frame!='primary':
            continue
        minute = f.clock[:2]
        require(f.clock in ('10:00','15:00') and (f.game,minute) not in seen, 'clock')
        seen.add((f.game,minute))
        game = m[m.game==f.game]
        require(set(game.team)=={f.blue,f.red} and len(game)==10, 'sides')
        values = [s.split() for s in (f.blue_cs,f.red_cs,f.blue_gd)]
        require(all(len(s)==5 for s in values), 'HUD width')
        for role,(l,r,g) in zip(ROLES.values(),zip(*values)):
            pair = game[game.role==role].set_index('team')
            for team,sign in [(f.blue,1),(f.red,-1)]:
                idx = m.index[(m.game==f.game)&(m.role==role)&(m.team==team)].item()
                if '-' not in (l,r):
                    m.loc[idx,'csd'+minute] = sign*(int(l)-int(r))
                if minute=='10':
                    if g!='-':
                        m.loc[idx,'gd10'] = sign*int(g)
                    continue
                src = pair.loc[team,'provider_gd15']
                if g=='-':
                    tag,short = f.rounded.split()
                    require(tag==role and short.endswith('K'), 'rounded field')
                    status = 'rounded_only' if abs(sign*src-float(short[:-1])*1000)<=50 else 'conflict'
                elif sign*int(g)==src:
                    status = 'exact'
                    m.loc[idx,'gd15'] = int(src)
                else:
                    status = 'conflict'
                m.loc[idx,'gd15_status'] = status
    return m.sort_values(['game','player_id'])


def mids(m, frames):
    m = m.copy()
    sides = pd.read_csv(REF/'side_review.csv').set_index(['series','number'])
    m['gd10_status'] = m.gd10.map(lambda v: 'hidden_or_unseen' if pd.isna(v) else 'hud')
    m['hud15'] = m.gd15.astype('Int64').astype('string')
    # Recover the displayed values from the private primary frames.
    for row in pd.read_csv(REF/'clock_frames.csv').itertuples():
        if row.frame!='primary' or row.clock!='15:00':
            continue
        for role,raw in zip(ROLES.values(),row.blue_gd.split(),strict=True):
            if raw=='-':
                tag,raw=row.rounded.split()
                require(tag==role,'rounded role')
            blue=raw.lstrip('+')
            red=blue[1:] if blue.startswith('-') else '-'+blue
            mask=(m.game==row.game)&(m.role==role)&m.hud15.isna()
            m.loc[mask,'hud15']=m.loc[mask,'team'].map({row.blue:blue,row.red:red})
    main = frames[frames.frame.isin(['primary','hidden','lag'])]
    expected = {(g,t) for g in (10,11,12,13,35,37,48,49) for t in ('10:00','15:00')}
    require(len(main)==16 and set(zip(main.game,main.clock))==expected,'mid coverage')
    for f in main.itertuples():
        pair = m[(m.game==f.game)&(m.role=='Mid')]
        knight = pair[pair.player=='Knight'].iloc[0]
        require(len(pair)==2 and sides.loc[(knight.series,knight.number),f.side]=='Bilibili Gaming','mid side')
        if f.frame=='hidden':
            require(pd.isna(f.gd) and pd.isna(f.knight_cs) and pd.isna(f.other_cs),'hidden')
            continue
        require(all(v>=0 and int(v)==v for v in (f.knight_cs,f.other_cs)),'CS')
        for i,row in pair.iterrows():
            sign = 1 if row.player=='Knight' else -1
            m.at[i,'csd'+f.clock[:2]] = sign*int(f.knight_cs-f.other_cs)
            if f.clock=='10:00':
                m.at[i,'gd10_status'] = 'lag' if f.frame=='lag' else 'hud'
                if f.frame!='lag':
                    m.at[i,'gd10'] = sign*int(f.gd)
                continue
            src = row.provider_gd15
            value = str(f.gd)
            m.at[i,'hud15'] = value if sign==1 else (value[1:] if value.startswith('-') else '-'+value)
            if pd.isna(src):
                status = 'hud_only'
            elif value.endswith('K'):
                status = 'rounded_only' if abs(sign*src-float(value[:-1])*1000)<=50 else 'conflict'
            elif sign*int(value)==src:
                status = 'exact'
                m.at[i,'gd15'] = int(src)
            else:
                status = 'conflict'
            m.at[i,'gd15_status'] = status
    return m


def build():
    a = assemble()[0]
    m = reconcile(a,pd.read_csv(REF/'gol_lane.csv'),pd.read_csv(REF/'clock_frames.csv'))
    frames = pd.read_csv(REF/'knight_frames.csv')
    m = mids(m,frames)
    opp = m[['game','role','team','player','champion','gold_earned','CS']]
    m = m.merge(opp,on=['game','role'],suffixes=('','_opp'))
    m = m[m.team!=m.team_opp].copy()
    require(len(m)==490 and not m.duplicated(['game','player_id']).any(), 'opponent')
    m['end_gd'] = m.gold_earned-m.gold_earned_opp
    m['end_csd'] = m.CS-m.CS_opp
    m = m['game series number team player_id player role champion player_opp champion_opp win gd10 gd10_status csd10 gd15 csd15 xpd10 xpd15 provider_gd15 hud15 gd15_status end_gd end_csd source'.split()]
    k = m[m.player=='Knight'].merge(pd.read_csv(REF/'knight_video.csv'),on='game',validate='1:1')
    require(len(k)==11 and k.url.nunique()==11, 'VOD index')
    k['swing_after15'] = k.end_gd-k.gd15
    events = frames.merge(k[['game','url']],on='game',validate='m:1')
    events['link'] = events.url+'&t='+events.video.map(lambda t:str(int(t[:2])*60+int(t[3:]))+'s')
    OUT.mkdir(exist_ok=True,parents=True)
    events.to_csv(OUT/'review_windows.csv',index=False,float_format='%.0f',lineterminator='\n')
    for name,df in [('lanes',m),('knight',k),('conflicts',m[m.gd15_status=='conflict'])]:
        df.to_csv(OUT/(name+'.csv'),index=False,float_format='%.0f',lineterminator='\n')
    return m,k


if __name__=='__main__':
    m,k = build()
    print(m.gd15_status.value_counts())
    print(k['game gd10 csd10 provider_gd15 csd15 end_gd end_csd'.split()].to_string(index=False))

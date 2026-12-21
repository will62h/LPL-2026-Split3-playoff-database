"""Read-only dashboard adapters over the validated Phase 2 and 2.5 exports."""
from pathlib import Path
import pandas as pd
from research.build import summarize

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'
STATES = ('fearless','banned','selected','eligible')
PAPERS = ['Meta','Fearless','Mid_Jungle','Knight_Advanced']


def sources():
    return {**{k:REPORTS/'phase25'/f'{k}.csv' for k in
            ('colors','states','priority','functional','sensitivity','peers','knight','vod_queue','paired')},
            **{k:REPORTS/'phase2'/f'{k}.csv' for k in ('mid','players','actions')},
            'replay':REPORTS/'tables/replay.csv','names':ROOT/'data/reference/dashboard_names.csv',
            'series':ROOT/'data/processed/series.csv','teams':ROOT/'data/processed/teams.csv'}


def load():
    data = {k:pd.read_csv(v) for k,v in sources().items()}
    m = data['mid'].merge(data['colors'][['game','team','color','url']],on=['game','team'],validate='1:1')
    m['result'] = m.win.map({1:'W',0:'L'})
    data['knight']['result'] = data['knight'].win.map({1:'W',0:'L'})
    if len(m)!=98 or not m.groupby('game').color.nunique().eq(2).all():
        raise ValueError('Invalid map-color coverage')
    actions = data['actions'].rename(columns={'game_id':'game','action_kind':'action'})
    expected = actions.merge(m[['game','team_id','team']],on=['game','team_id'],validate='m:1')
    replay = data['replay'].merge(expected[['game','step','team','action','champion']],
                                  on=['game','step','team','action','champion'],validate='1:1')
    if len(replay)!=980 or set(replay.champion)!=set(data['names'].champion_name):
        raise ValueError('Draft version mismatch')
    data['replay'] = replay.merge(m[['game','team','color']],on=['game','team'],validate='m:1')
    data['mid'] = m
    return data


def subset(m,team=None,color=None,number=None):
    for key,value in [('team',team),('color',color),('number',number)]:
        if value is not None:
            m = m[m[key]==value]
    return m.copy()


def summary(frame,key):
    x = summarize(frame,key)
    x['wr'] = 100*x.win_rate
    return x


def pairs(frame,other):
    x = frame.groupby(['champion',other]).agg(n=('game','size'),wins=('win','sum'),
        series_n=('series','nunique'),pair_pct=('pair_pct','mean'),gap_pp=('gap_pp','mean')).reset_index()
    x['wr'] = x.wins/x.n*100
    return x.sort_values(['n','champion',other],ascending=[False,True,True])


def state(row):
    return {k:([] if pd.isna(row[k]) else row[k].split('|')) for k in STATES}


def lock_rates(data,checkpoint):
    x = data['priority'].copy()
    x['den'] = x[checkpoint+'_n']
    x['chosen'] = x[checkpoint+'_picks']
    x['rate'] = 100*x[checkpoint+'_rate']
    x['presence'] *= 100
    if checkpoint=='fixed':
        x=x[x.roles==1]
    return x.sort_values(['rate','n'],ascending=False)


def series_results(data):
    teams = data['teams'].set_index('Team_ID').Team_Abbreviation
    wins = data['mid'].groupby(['series','team']).win.sum()
    records=[]
    for row in data['series'].itertuples():
        s = row.Series_ID
        a,b = teams[row.Series_Team1ID],teams[row.Series_Team2ID]
        records.append([s,row.Series_Date,a,f'{wins[s,a]} – {wins[s,b]}',b,teams[row.Series_WinnerTeamID]])
    return pd.DataFrame(records,columns=['series','date','team1','score','team2','winner'])


def export(frame):
    return frame.to_csv(index=False,float_format='%.6f',lineterminator='\n').encode('utf-8-sig')

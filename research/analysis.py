"""One analysis path for CSV imports, notebook exhibits and MySQL parity."""
from pathlib import Path
import numpy as np
import pandas as pd
from research.build import TAGS, summarize
from research.phase1 import require

OUT = Path('reports/phase2')
JUNGLE = {
    'initiation':"Jarvan IV|Maokai|Nautilus|Nocturne|Sejuani|Skarner|Vi|Wukong",
    'skirmish':"Lee Sin|Pantheon|Trundle|Xin Zhao",
    'burst':"Naafiri|Qiyana",
    'other':"Cho'Gath|Jayce|Poppy|Shyvana"
}


def read(name):
    return pd.read_csv(OUT/(name+'.csv'))


def base(name):
    df = pd.read_csv('data/processed/'+name+'.csv')
    df.columns = [c.split('_',1)[1] for c in df]
    return df


def assemble():
    def phase(name):
        return pd.read_csv('reports/phase1/P1'+name+'.csv')
    games = base('games').rename(columns={'ID':'game_id','SeriesID':'series','Number':'number'})
    d = phase('Action').merge(phase('Champion'),on='champion_id',validate='m:1').merge(
        games,on='game_id',validate='m:1').rename(columns={'champion_name':'champion','modeled_step':'step'})
    a = d.query("action_kind=='pick'").merge(phase('Player'),on=['game_id','team_id','player_id'],validate='1:1')
    a = a.merge(phase('Team'),on=['game_id','team_id'],validate='m:1').rename(columns={
        'game_id':'game','selection_slot':'slot','source_role':'role','kp_pct':'KP_pct'})
    a.player_id = a.player_id.astype(int)
    a['team'] = a.team_id.map(base('teams').set_index('ID').Abbreviation)
    a['player'] = a.player_id.map(base('players').set_index('ID').Name)
    a['win'] = (a.team_id==a.WinnerTeamID).astype(int)
    a = a.merge(base('player_game_stats').rename(columns={'PlayerID':'player_id','GameID':'game',
        'Kills':'kills','Deaths':'deaths','Assists':'assists'}),on=['game','player_id'],validate='1:1')
    require(len(a)==490 and (a.champion==a.ChampionPlayed).all(),'pick alignment')
    a['minutes'] = a.Duration/60
    for key,col in [('DPM','damage'),('GPM','gold_earned'),('CSPM','CS')]:
        a[key] = a[col]/a.minutes
    a['damage_pct'] = 100*a.damage/a.team_damage
    a['gold_pct'] = 100*a.gold_earned/a.team_gold
    a['ratio'] = a.damage_pct/a.gold_pct
    m = a[a.role=='Mid'].copy()
    j = a[a.role=='Jungle'][['game','team_id','player','champion','damage_pct']]
    j.columns = ['game','team_id','jungler','jungle','jg_pct']
    m = m.merge(j,on=['game','team_id'],validate='1:1')
    other = m[['game','team_id','player','champion','step']].copy()
    other.columns = ['game','other_team','opponent','against','other_step']
    m = m.merge(other,on='game').query('team_id!=other_team').sort_values(['series','number','team_id'])
    require(len(m)==98 and m.query('player_id==22').player.unique().tolist()==['Knight'],'mid identity')
    m['later'] = m.step>m.other_step
    m['early'] = m.step<=12
    m['previous'] = m.groupby(['series','team_id']).win.shift().map({1:'win',0:'loss'}).fillna('opening')
    m['tags'] = m.champion.map(lambda c:'|'.join(k for k,v in TAGS.items() if c.replace(' ','_') in v.split()))
    m['jg_tag'] = m.jungle.map({v:k for k,s in JUNGLE.items() for v in s.split('|')})
    m['pair_pct'] = m.damage_pct+m.jg_pct
    m['gap_pp'] = m.damage_pct-m.jg_pct
    m['duration'] = np.where(m.minutes<30,'under 30','30+')
    return a,m,d


def availability(d,m):
    pool = set(d.champion)
    locks = set(zip(m.game,m.step))
    rows = []
    for series,group in d.groupby('series'):
        prior = set()
        for game,g in group.groupby('game_id'):
            banned,selected = set(),set()
            for r in g.sort_values('step').itertuples():
                eligible = pool-prior-banned-selected
                require(r.champion in eligible,'scenario conflict')
                if (game,r.step) in locks:
                    for c in sorted(eligible):
                        rows.append((game,r.team_id,c,int(c==r.champion)))
                (selected if r.action_kind=='pick' else banned).add(r.champion)
            prior.update(selected)
    return pd.DataFrame(rows,columns=['game','team_id','champion','chosen'])


def build():
    OUT.mkdir(exist_ok=True)
    a,m,d = assemble()
    opp = availability(d,m)
    summary = opp.groupby('champion').chosen.agg(['size','sum'])
    counts = pd.crosstab(d.champion,d.action_kind)
    meta = summarize(m,'champion').join(counts,on='champion').join(summary,on='champion')
    require(meta.n.eq(meta['sum']).all(),'mid counts')
    meta['presence'] = (meta['ban']+meta['pick'])/m.game.nunique()
    meta['pick_rate'] = meta.n/m.game.nunique()
    meta['conditional'] = meta.n/meta['size']
    meta['users'] = meta.champion.map(m.groupby('champion').player.nunique())
    meta['tier'] = np.select([(meta.n>=5)&(meta.presence>=.4)&(meta.users>=4),meta.n>=5],
                             ['contested','regular'],default='limited')
    meta = meta.rename(columns={'size':'opportunities'}).drop(columns='sum').sort_values('n',ascending=False)
    players = summarize(m,'player')
    for col in ['DPM','GPM','CSPM','KP_pct','ratio','effective','damage_pct','gold_pct']:
        x = players[col]
        players[col+'_z'] = (x-x.mean())/x.std(ddof=0)
        players[col+'_pctile'] = x.rank(pct=True)*100
    pairs = m.groupby(['champion','jungle']).agg(n=('game','size'),wins=('win','sum'),
        teams=('team','nunique'),combined=('pair_pct','mean'),mid_minus_jg=('gap_pp','mean')).reset_index()
    pairs['win_rate'] = pairs.wins/pairs.n
    k = m[m.player_id==22]
    splits = pd.concat([summarize(k,col).rename(columns={col:'group'}).assign(split=col)
        for col in ['series','champion','slot','opponent','number','duration','win','tags','jungle','against']])
    tags = m.assign(tag=m.tags.str.split('|')).explode('tag')
    games = m.groupby('number').agg(n=('game','size'),series_n=('series','nunique'),
        pool=('champion','nunique'),early=('early','sum'),step=('step','mean')).reset_index()
    games['excluded'] = (games.number-1)*10
    games['remaining'] = d.champion.nunique()-games.excluded
    results = dict(mid=m,opportunities=opp,priority=meta,players=players,duos=pairs,knight=splits,
        games=games,matchups=summarize(m,['champion','against']),series=summarize(m,['player','series']),
        tags=summarize(tags,['number','tag']),pair_tags=summarize(tags,['tag','jg_tag']),
        teams=summarize(m,['team','slot']),preference=summarize(m,['team','player','champion']),
        adaptation=summarize(m,['previous','slot']),actions=d[['series','game_id','number','team_id',
        'step','action_kind','champion']])
    for name,frame in results.items():
        frame.to_csv(OUT/(name+'.csv'),index=False,float_format='%.8f',lineterminator='\n')
    return results


def verify(db):
    data = build()
    cur = db.cursor()
    def query(s):
        cur.execute(s)
        return pd.DataFrame(cur.fetchall(),columns=cur.column_names)
    def compare(sql,expected,keys):
        x = query(sql)
        y = expected[list(x.columns)]
        for col in x.columns:
            if pd.api.types.is_numeric_dtype(y[col]):
                x[col] = pd.to_numeric(x[col])
        pd.testing.assert_frame_equal(*[v.sort_values(keys).reset_index(drop=True) for v in [x,y]],
            check_dtype=False,check_exact=False,atol=0.00002,rtol=0)
        return len(x)
    return dict(mid=compare("""SELECT game_id game,player_id,team_id,champion_name champion,
        jungle,opponent_pick against_pick,won win,dpm DPM,gpm GPM,cspm CSPM,kp_pct KP_pct,
        damage_pct,gold_pct FROM v2_mid""",data['mid'].rename(columns={'against':'against_pick'}),['game','team_id']),
        decisions=compare("""SELECT game_id game,team_id,champion_name champion,chosen
        FROM v2_opportunities JOIN P1Champion USING(champion_id)""",data['opportunities'],['game','team_id','champion']),
        priority=compare("""SELECT champion_name champion,picks_all pick,bans_all ban,mid_picks n,
        opportunities FROM v2_priority WHERE mid_picks>0""",data['priority'],['champion']),
        players=compare("""SELECT Player_Name player,COUNT(*) n,SUM(won) wins,AVG(dpm) DPM,
        AVG(gpm) GPM,AVG(kp_pct) KP_pct,COUNT(kp_pct) KP_n FROM v2_mid m JOIN Player p
        ON p.Player_ID=m.player_id GROUP BY Player_Name""",data['players'],['player']),
        matchups=compare("""SELECT champion_name champion,opponent_pick opponent_champ,
        COUNT(*) n,SUM(won) wins FROM v2_mid GROUP BY champion_name,opponent_pick""",
        data['matchups'].rename(columns={'against':'opponent_champ'}),['champion','opponent_champ']),
        series=compare("""SELECT Player_Name player,series_id series,COUNT(*) n,SUM(won) wins,
        AVG(dpm) DPM FROM v2_mid m JOIN Player p ON p.Player_ID=m.player_id
        GROUP BY Player_Name,series_id""",data['series'],['player','series']),
        pairs=compare("""SELECT champion_name champion,jungle,COUNT(*) n,SUM(won) wins FROM v2_mid
        GROUP BY champion_name,jungle""",data['duos'],['champion','jungle']))


if __name__=='__main__':
    build()

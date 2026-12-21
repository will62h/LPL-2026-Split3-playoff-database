"""Run from the repository root. No network or database writes."""
import json
from pathlib import Path
import pandas as pd
import numpy as np

OUT = Path("reports/tables")
# F and S denote first and second selecting teams, independent of map side.
ORDER = [('ban','FSFSFS'), ('pick','FSSFFS'), ('ban','SFSF'), ('pick','SFFS')]
TAGS = {
    'control':'Orianna Viktor Syndra Anivia Azir Taliyah Hwei Lissandra',
    'scaling':'Ryze Viktor Azir Yone Tristana Corki Anivia',
    'roaming':'Ryze Ahri Galio Taliyah Twisted_Fate',
    'assassin':'Akali LeBlanc',
    'skirmisher':'Sylas Yone Aurora Akali',
    'utility':'Galio Lissandra Annie Orianna Twisted_Fate',
    'burst':'Annie Syndra LeBlanc Ahri',
    'unreviewed':'Locke'
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def replay(game, prior, universe):
    draft = game['draft']
    teams = {}
    for slot, key in zip('FS', ['team1','team2']):
        picks = draft[key]['picks']
        team, = [t for t in game['teams'] if set(picks) == {p['champion'] for p in t['players']}]
        teams[slot] = team
    check(teams['F']['team']['name'] == draft['first_pick'].removesuffix('.CN'), 'first selection')
    used = {'pick':set(), 'ban':set()}
    rows = []
    for phase, (kind, slots) in enumerate(ORDER, 1):
        for slot in slots:
            index = sum(r['slot']==slot and r['action']==kind for r in rows)
            c = draft['team1' if slot=='F' else 'team2'][kind+'s'][index]
            eligible = universe - prior - used['ban'] - used['pick']
            check(c in eligible, (game['game_id'], c))
            rows.append(dict(step=len(rows)+1, phase=phase, slot=slot,
                             team=teams[slot]['team']['short'], action=kind, champion=c,
                             fearless=sorted(prior), banned=sorted(used['ban']),
                             selected=sorted(used['pick']), eligible=sorted(eligible)))
            used[kind].add(c)
    return rows, teams


def extract():
    source = pd.read_csv('data/raw/source_map.csv', dtype={'patch':str})
    games = {g['game_id']:g for f in sorted(Path('scripts/cache').glob('*.json'))
             for g in json.loads(f.read_text(encoding='utf8'))['games']}
    check(len(games)==len(source)==49 and source.source_game_id.is_unique,'coverage')
    universe = {c for g in games.values() for k in ['team1','team2']
                for field in ['picks','bans'] for c in g['draft'][k][field]}
    actions, mids = [], []
    for series, group in source.groupby('Series_ID'):
        prior = set()
        last = {}
        for n, row in enumerate(group.sort_values('Game_ID').itertuples(),1):
            g = games[row.source_game_id]
            check(g['n']==n and g['patch']==row.patch and g['draft']['is_complete'],'mapping')
            key = dict(series=series, game=row.Game_ID, number=n, patch=row.patch)
            steps, teams = replay(g, prior, universe)
            actions.extend(key | r for r in steps)
            prior.update(r['champion'] for r in steps if r['action']=='pick')
            pair = []
            for slot,t in teams.items():
                players = t['players']
                roles = {p['role']:p for p in players}
                m = roles['Mid']
                c = m['champion']
                team = t['team']['short']
                minutes = g['duration_seconds']/60
                kills = sum(p['kills'] for p in players)
                ds, gs = [100*m[k]/sum(p[k] for p in players) for k in ('damage','gold')]
                pick, = [r for r in steps if r['champion']==c]
                tags = '|'.join(k for k,v in TAGS.items() if c.replace(' ','_') in v.split())
                check(tags and pick['slot']==slot,'role')
                pair.append(key | dict(team=team, player=m['name'], champion=c, tags=tags,
                    jungle=roles['Jungle']['champion'], jungler=roles['Jungle']['name'],
                    lineup=' | '.join(t['picks']), slot=slot, step=pick['step'],
                    previous=last.get(team,'opening'), win=int(t['is_winner']), minutes=minutes,
                    kills=m['kills'], deaths=m['deaths'], assists=m['assists'],
                    DPM=m['damage']/minutes, GPM=m['gold']/minutes, CSPM=m['cs']/minutes,
                    damage_pct=ds, gold_pct=gs, ratio=ds/gs,
                    KP_pct=100*(m['kills']+m['assists'])/kills if kills else None,
                    **{k:m[k] for k in ('gold_at_15','cs_at_15','xp_at_15')}))
                last[team] = 'win' if t['is_winner'] else 'loss'
            for a,b in [pair,pair[::-1]]:
                mids.append(a | dict(opponent=b['player'], against=b['champion'], later=a['step']>b['step']))
    return pd.DataFrame(mids), pd.DataFrame(actions)


def summarize(m, keys):
    g = m.groupby(keys)
    out = g.agg(n=('game','size'), wins=('win','sum'), pool=('champion','nunique'),
                DPM_sd=('DPM','std'), KP_n=('KP_pct','count'))
    out['losses'] = out.n-out.wins
    out['win_rate'] = out.wins/out.n
    out['KDA'] = (g.kills.sum()+g.assists.sum())/g.deaths.sum().replace(0,np.nan)
    out['bits'] = g.champion.apply(lambda x: -(lambda p: (p*np.log2(p)).sum())(x.value_counts(normalize=True)))
    out['effective'] = 2**out.bits
    return out.join(g[['minutes','DPM','GPM','CSPM','damage_pct','gold_pct','ratio','KP_pct','later']].mean()).reset_index()


def build():
    m,d = extract()
    OUT.mkdir(exist_ok=True)
    def save(name, frame):
        frame.to_csv(OUT/(name+'.csv'),index=False,float_format='%.6f')
    save('mid',m)
    for col in ['fearless','banned','selected','eligible']:
        d[col] = d[col].map('|'.join)
    save('replay',d)
    meta = summarize(m,'champion')
    meta['pick_rate'] = meta.n/m.game.nunique()
    for col in ['team','player']:
        meta[col+'s'] = meta.champion.map(m.groupby('champion')[col].nunique())
    for action in ['ban','pick']:
        counts = d[d.action==action].champion.value_counts()
        meta[action+'s_all_roles'] = meta.champion.map(counts).fillna(0).astype(int)
    meta['presence'] = (meta.bans_all_roles+meta.picks_all_roles)/m.game.nunique()
    # Count decisions at which the eventual mid was locked, conditional on earlier actions.
    opportunities = d.merge(m[['game','step']],on=['game','step'],validate='1:1')
    meta['opportunities'] = meta.champion.map(opportunities.eligible.str.split('|').explode().value_counts())
    meta['conditional'] = meta.n/meta.opportunities
    save('meta',meta.sort_values('n',ascending=False))
    players = summarize(m,'player')
    for col in ['DPM','GPM','KP_pct','ratio','effective']:
        x = players[col]
        players[col+'_z'] = (x-x.mean())/x.std(ddof=0)
        players[col+'_pctile'] = x.rank(pct=True)*100
    save('players',players)
    for name,keys in dict(matchups=['champion','against'],duos=['champion','jungle'],
                          preference=['team','player','champion'],adaptation=['previous','slot'],
                          progress=['number','slot'],archetypes=['tag']).items():
        frame = m.assign(tag=m.tags.str.split('|')).explode('tag') if name=='archetypes' else m
        save(name,summarize(frame,keys))
    knight = m[m.player=='Knight'].copy()
    knight['duration'] = np.where(knight.minutes<30,'under 30','30+')
    save('knight',pd.concat([summarize(knight,k).rename(columns={k:'group'}).assign(split=k)
          for k in ['champion','opponent','series','slot','number','duration','win','jungle','tags']]))


if __name__ == '__main__':
    build()

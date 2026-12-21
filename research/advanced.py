"""Phase 2.5. Run from the project root, after Phase 2."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import sys
import pandas as pd
import numpy as np

from research.analysis import assemble, base, read
from research.phase1 import require

OUT = Path('reports/phase25')
REF = Path('data/reference')
DD = 'https://ddragon.leagueoflegends.com/cdn/16.17.1/data/en_US/champion.json'
# Analyst judgments about capabilities, never observed event labels.
JUNGLE = {
    'engage': "Jarvan IV|Maokai|Nautilus|Nocturne|Pantheon|Sejuani|Skarner|Vi|Wukong",
    'frontline': "Cho'Gath|Jarvan IV|Maokai|Nautilus|Poppy|Sejuani|Shyvana|Skarner|Trundle|Xin Zhao",
    'mobility': "Jarvan IV|Lee Sin|Naafiri|Nocturne|Pantheon|Qiyana|Vi|Wukong|Xin Zhao",
    'poke': 'Jayce'
}


def catalog(path):
    raw = Path(path).read_bytes()
    dd = json.loads(raw)
    require(dd['version']=='16.17.1','catalog version')
    data = pd.DataFrame(dd['data'].values())[['name','id','key']]
    mapping = pd.read_csv('reports/phase1/P1Champion.csv').merge(data,left_on='champion_name',
              right_on='name',validate='1:1').drop(columns='name')
    require(len(mapping)==94 and mapping.key.is_unique,'unmatched or duplicate Riot name')
    mapping.assign(version=dd['version'],sha256=hashlib.sha256(raw).hexdigest()).to_csv(
        REF/'riot_ids.csv',index=False,lineterminator='\n')


def sides(m):
    codes = base('teams').set_index('Name').Abbreviation
    s = pd.read_csv(REF/'side_review.csv',dtype={'patch':str})
    for field in ['blue','red','winner']:
        s[field] = s[field].str.removesuffix('.CN').map(codes)
    s = s.rename(columns={'minutes':'external_minutes'})
    x = m.merge(s,on=['series','number'],validate='m:1')
    require(len(x)==98 and s.shape[0]==49 and x.patch.eq('26.17').all(),'scope')
    require((x.minutes-x.external_minutes).abs().le(.051).all(),'duration')
    require(x.win.eq(x.team.eq(x.winner)).all(),'result mismatch')
    x['color'] = np.where(x.team==x.blue,'blue','red')
    require((x.team.eq(x.blue)^x.team.eq(x.red)).all() and
            x.groupby('game').color.nunique().eq(2).all(),'lineups')
    require(x.color.eq(x.source_side.map({1:'blue',2:'red'})).all(),'side conflict')
    return x


def audit(a,m,d):
    pool = set(d.champion)
    mids = set(m.champion)
    mid_only = mids-set(a[a.role!='Mid'].champion)
    options = []
    for r in m.itertuples():
        past = d[(d.series==r.series)&(d.number<r.number)&(d.action_kind=='pick')]
        game = d[d.game_id==r.game]
        earlier = game[game.step<r.step]
        banned = set(earlier[earlier.action_kind=='ban'].champion)
        selected = set(earlier[earlier.action_kind=='pick'].champion)
        first = game[game.step<7]
        sets = [set(past.champion),banned,selected]
        require(sum(map(len,sets))==len(set.union(*sets)),'exclusion overlap')
        for c in pool:
            available = c not in set.union(*sets)
            options.append((r.game,r.team_id,r.series,r.number,c,c==r.champion,
                c not in sets[0],c not in sets[0]|set(first.champion),available,
                available and r.champion in mid_only,c in sets[0],c in banned,c in selected))
    o = pd.DataFrame(options,columns='game team_id series number champion chosen start rotation open fixed prior ban taken'.split())
    key = ['game','team_id','champion']
    ref = read('opportunities')
    require(set(map(tuple,o[o.open][key].values))==set(map(tuple,ref[key].values)),'availability disagreement')
    require(o[o.chosen].open.all() and o.chosen.sum()==98,'invalid numerator')
    out = read('priority')[['champion','n','users','presence','tier']].copy()
    for col in ['start','rotation','open','fixed']:
        g = o[o[col]].groupby('champion').chosen
        out[col+'_n'] = out.champion.map(g.size())
        out[col+'_picks'] = out.champion.map(g.sum())
        out[col+'_rate'] = out[col+'_picks']/out[col+'_n']
    counts = m.groupby('champion').agg(early=('early','sum'),later=('later','sum'))
    out = out.join(counts,on='champion')
    out['roles'] = out.champion.map(a.groupby('champion').role.nunique())
    out['first_pick'] = out.champion.map(m[m.step==7].champion.value_counts()).fillna(0).astype(int)
    out['excluded_g3'] = out.champion.map(o[o.number==3].groupby('champion').prior.sum()/2)
    for n in [2,3]:
        out[f'g{n}'] = out.champion.map(m[m.number==n].champion.value_counts()).fillna(0).astype(int)
    # Remove BOTH teams' observations for each omitted series.
    s = o[o.open & o.champion.isin(mids)].groupby(['champion','series']).chosen.agg(['sum','size'])
    loo = []
    for r in out.itertuples():
        part = s.loc[r.champion].reindex(range(1,13),fill_value=0)
        den = r.open_n-part['size']
        v = (r.n-part['sum'])/den.replace(0,np.nan)
        loo.append((v.min(),v.max()))
    out[['loo_min','loo_max']] = loo
    return out,o[o.champion.isin(mids)].groupby(['number','champion'])[['prior','ban','taken','open','chosen']].sum().reset_index()


def advanced():
    a,raw,d = assemble()
    m = sides(raw)
    j = a[a.role=='Jungle'][['game','team_id','gold_pct','step']].rename(columns={'gold_pct':'jg_gold','step':'jg_step'})
    m = m.merge(j,on=['game','team_id'],validate='1:1')
    m['jg_tags'] = m.jungle.map(lambda c:'|'.join(t for t,names in JUNGLE.items() if c in names.split('|')))
    require(m.jg_tags.ne('').all(),'missing jungle tag')
    m['team_dpm'] = m.team_damage/m.minutes
    m['team_gpm'] = m.team_gold/m.minutes
    m['duo_gold'] = m.gold_pct+m.jg_gold
    m['mid_first'] = m.step<m.jg_step
    m['lineup'] = m.set_index(['game','team_id']).index.map(a.sort_values('role').groupby(
        ['game','team_id']).champion.agg(' | '.join))
    m['opponent_record'] = m.opponent.map(m.groupby('player').win.mean())
    for role in ['Top','Bot','Support']:
        m[role+'_share'] = m.set_index(['game','team_id']).index.map(a[a.role==role].set_index(
            ['game','team_id']).damage_pct)
    m['gpm_rank_minus_dpm_rank'] = m.GPM.rank(pct=True)-m.DPM.rank(pct=True)
    priority,states = audit(a,m,d)
    paired = m.pivot_table(index='series',columns='number',values='early',aggfunc='sum')[[2,3]]
    paired.columns = ['g2','g3']
    paired['length'] = m.groupby('series').number.max()
    paired['delta'] = paired.g3-paired.g2
    paired['omit_pp'] = (paired.delta.sum()-paired.delta)*100/22
    paired = paired.reset_index()
    z = m[m.number.isin([2,3])]
    team = z.pivot_table(index='team',columns='number',values='early',aggfunc='sum')[[2,3]]
    team.columns = ['g2','g3']
    team['series_n'] = z.groupby('team').series.nunique()
    tag = m.assign(mid_tag=m.tags.str.split('|'),jg_tag2=m.jg_tags.str.split('|'))
    expanded = tag.explode('mid_tag')
    cross = expanded.explode('jg_tag2')
    def group(df,keys):
        return df.groupby(keys).agg(n=('game','size'),wins=('win','sum'),series_n=('series','nunique'),
            early=('early','sum'),later=('later','sum'),mid_first=('mid_first','sum'),
            gold=('duo_gold','mean'),damage=('pair_pct','mean'),mid_gold=('gold_pct','mean'),
            DPM=('DPM','mean'),team_DPM=('team_dpm','mean'),GPM=('GPM','mean'),
            ratio=('ratio','mean'),KP=('KP_pct','mean'),kp_n=('KP_pct','count')).reset_index()
    k = m[m.player_id==22].copy()
    p = group(m,'player')
    p['mean_damage_share'] = p.player.map(m.groupby('player').damage_pct.mean())
    p['mean_product'] = p.team_DPM*p.mean_damage_share/100
    p['cov_term'] = p.DPM-p.mean_product
    p['pooled_share'] = 100*p.DPM/p.team_DPM
    p['standard_DPM'] = p.pooled_share*m.team_dpm.mean()/100
    p['GPM_pctile'] = p.GPM.rank(pct=True)*100
    p['DPM_pctile'] = p.DPM.rank(pct=True)*100
    # Compare the same champion on other playoff teams without counting Knight.
    others = m[m.player_id!=22]
    k['same_champ_n'] = k.champion.map(others.champion.value_counts()).fillna(0)
    k['other_DPM'] = k.champion.map(others.groupby('champion').DPM.mean())
    k['gap'] = k.DPM-k.other_DPM
    k['priority'] = np.select([k.champion=='Orianna',k.opponent=='Shanks',
        k.DPM.isin([k.DPM.min(),k.DPM.max()])],[1,2,3],default=4)
    k['extreme'] = np.select([k.DPM==k.DPM.max(),k.DPM==k.DPM.min()],['high','low'],default='')
    k['rank_gap'] = k.gpm_rank_minus_dpm_rank.abs()
    k = k.sort_values(['priority','rank_gap'],ascending=[True,False])
    omit = []
    for sid in sorted(k.series.unique()):
        f = m[m.series!=sid]
        ranks = f.groupby('player')[['GPM','CSPM','KP_pct','DPM']].mean().rank(ascending=False)
        omit.append([sid,len(f[f.player_id==22]),f[f.player_id==22].DPM.mean(),*ranks.loc['Knight']])
    results = dict(priority=priority,states=states,paired=paired,teams=team.reset_index(),
        colors=m[['game','series','number','team','color','slot','source_side','win','url']],
        color_summary=group(m,['color','slot']),functional=group(cross,['mid_tag','jg_tag2']),
        functional_games=group(cross,['number','mid_tag','jg_tag2']),mid_tags=group(expanded,['number','mid_tag']),
        jungle_tags=group(tag.explode('jg_tag2'),['number','jg_tag2']),peers=p,results=group(m,['player','win']),
        knight=k,knight_tags=group(expanded[expanded.player_id==22],'mid_tag'),
        sensitivity=pd.DataFrame(omit,columns='omitted n DPM GPM_rank CSPM_rank KP_rank DPM_rank'.split()),
        knight_context=pd.concat([group(k.assign(value=k[col]),'value').assign(dimension=col)
            for col in ['slot','early','duration','color','series','win','opponent','later']]),
        vod_queue=k[['priority','game','series','number','opponent','champion','against','jungle','extreme','rank_gap']])
    OUT.mkdir(exist_ok=True)
    for name,df in results.items():
        df.to_csv(OUT/(name+'.csv'),index=False,float_format='%.8f',lineterminator='\n')
    return results


if __name__=='__main__':
    if len(sys.argv)>1:
        catalog(sys.argv[1])
    advanced()

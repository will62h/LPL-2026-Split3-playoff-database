"""Build Phase 5.1 exports from a disposable MySQL instance, cross-check frozen inputs."""
from pathlib import Path
import sys, json, tempfile, shutil, os
import pandas as pd
from research import mysql_check as sql
from research.analysis import assemble

OUT=Path('analytics/phase51')
def results(db):
    def query(q):
        with db.cursor() as cur:
            cur.execute(q)
            return pd.DataFrame(cur.fetchall(),columns=cur.column_names)
    a,m,d=assemble()
    r=query("""SELECT v.game_id game,series_id series,game_no number,t.Team_Abbreviation team,
        v.source_role AS role,champion_name champion,modeled_step step,won win,
        g.Game_Duration Duration,p.gold_earned,p.damage,b.team_gold,b.team_damage
        FROM v2_roles v JOIN Team t ON v.team_id=t.Team_ID JOIN Game g ON v.game_id=g.Game_ID
        JOIN P1Player p ON p.game_id=v.game_id AND p.player_id=v.player_id
        JOIN P1Team b ON b.game_id=v.game_id AND b.team_id=v.team_id""")
    bans=query("""SELECT a.game_id,a.team_id,a.modeled_step step,a.action_kind,
        c.champion_name champion,b.selection_slot slot,a.source_position
        FROM P1Action a JOIN P1Champion c USING(champion_id) JOIN P1Team b USING(game_id,team_id)""")
    def check(x,y,keys):
        def norm(t):
            return t[x.columns].sort_values(keys).reset_index(drop=True)
        pd.testing.assert_frame_equal(norm(x),norm(y),check_dtype=False,atol=1e-8,rtol=0)
    check(r,a,['game','team','role'])
    check(bans,d.merge(pd.read_csv('reports/phase1/P1Team.csv').rename(columns={'selection_slot':'slot'}),on=['game_id','team_id']),['game_id','step'])
    states=query("""WITH s AS (
      SELECT m.game_id,m.team_id,m.game_no number,c.champion_name champion,
      m.champion_id=c.champion_id chosen,
      EXISTS(SELECT 1 FROM P1Action a JOIN Game g ON g.Game_ID=a.game_id
        WHERE a.champion_id=c.champion_id AND g.Game_SeriesID=m.series_id
        AND g.Game_Number<m.game_no AND a.action_kind='pick') hist,
      IFNULL(x.action_kind='ban' AND x.modeled_step<m.modeled_step,0) banned,
      IFNULL(x.action_kind='pick' AND x.modeled_step<m.modeled_step,0) taken,
      IFNULL(x.modeled_step<=6,0) first_ban
      FROM v2_mid m CROSS JOIN P1Champion c
      LEFT JOIN P1Action x ON x.game_id=m.game_id AND x.champion_id=c.champion_id
      WHERE c.champion_id IN (SELECT champion_id FROM v2_mid))
      SELECT number,champion,COUNT(*) decisions,SUM(hist) AS `prior`,SUM(banned) ban,
      SUM(taken) taken,SUM(1-hist-first_ban) rotation_open,SUM(1-hist-banned-taken) AS `open`,
      SUM(chosen) chosen FROM s GROUP BY number,champion ORDER BY number,champion""").astype(
        {k:'int64' for k in 'number decisions prior ban taken rotation_open open chosen'.split()})
    check(pd.read_csv('reports/phase25/states.csv'),states,['number','champion'])
    states['conditional']=states.chosen/states.open.replace(0,float('nan'))
    states['availability']=states.open/states.decisions
    b=bans.query("action_kind=='ban'")
    cass=b[b.champion=='Cassiopeia'].sort_values('game_id')
    r['position']=r.step.where(r.step<=12,r.step-4)-6
    r['gold']=100*r.gold_earned/r.team_gold
    r['dmg']=100*r.damage/r.team_damage
    mid=r[r.role=='Mid'].sort_values('game').copy()
    opp=mid[['game','team','champion','position']].add_prefix('opp_')
    mid=mid.merge(opp,left_on='game',right_on='opp_game').query('team!=opp_team').copy()
    mid['early']=mid.position<=6
    mid['before']=mid.position<mid.opp_position
    mid['after']=mid.position>mid.opp_position
    mid['first']=mid.position==1
    mid['last']=mid.position==10
    pos=mid.groupby('champion').agg(n=('game','size'),mean_position=('position','mean'),
        **{key:(key,'sum') for key in ['early','before','after','first','last']})
    for col in ['early','before','after','first','last']:
        pos[col+'_rate']=pos[col]/pos.n
    pos['roles']=r.groupby('champion').role.nunique()
    pos['bans']=b.champion.value_counts().reindex(pos.index,fill_value=0)
    pos['ban_rate']=pos.bans/49
    pos['pick_rate']=pos.n/49
    pos['presence']=(pos.bans+r.champion.value_counts().loc[pos.index])/49
    pos['tags']=m.groupby('champion').tags.first()
    pos['display_class']=pos.tags.str.split('|',regex=False).str[0]
    totals=states.groupby('champion').sum(numeric_only=True)
    pos['start_n']=totals.decisions-totals.prior
    pos['rotation_n']=totals.rotation_open
    pos['open_n']=totals.open
    pos['open_rate']=pos.n/pos.open_n
    pos['later']=pos.after
    pos['first_pick']=pos['first']
    ref=pd.read_csv('reports/phase25/priority.csv')
    pos=pos.loc[ref.champion].reset_index()
    check(ref[ref.columns.intersection(pos.columns)],pos,['champion'])
    trans=mid.query('number==2').merge(mid.query('number==3'),on=['series','team'],suffixes=('_2','_3'),validate='1:1')
    cases=[]
    for t in mid.query("champion=='Ryze'").itertuples():
        game=r[r.game==t.game]
        team=game[game.team==t.team].set_index('role')
        j=team.loc['Jungle']
        if j.champion not in ['Naafiri','Pantheon']:
            continue
        other=game[game.team!=t.team].set_index('role')
        cases.append(dict(game=t.game,series=t.series,number=t.number,team=t.team,opponent=t.opp_team,
          jungle=j.champion,mid_pick=t.position,jg_pick=j.position,opp_mid_pick=t.opp_position,
          seconds=t.Duration,win=t.win,mid_gold=t.gold,jg_gold=j.gold,mid_damage=t.dmg,jg_damage=j.dmg,
          **{'opp_'+role:other.loc[role].champion for role in ['Top','Jungle','Mid','Bot','Support']}))
    assert len(trans)==24 and len(cases)==7 and len(states)==105 and len(cass)==49
    opening=mid.query('number==1').merge(mid.query('number==2'),on=['series','team'],suffixes=('_1','_2'),validate='1:1')
    patches=query('SELECT game_id,patch_label FROM P1Source ORDER BY game_id')
    assert len(patches)==49 and patches.patch_label.eq('26.17').all()
    return dict(priority=pos,states=states,decisions=mid,transitions=trans,opening=opening,
                cases=pd.DataFrame(cases),cassiopeia=cass,patches=patches)

def run(exe):
    root=Path.cwd()
    def verify(db):
        sql.validate(db)
        sql.execute(db,'migrations/V004__knight.sql')
        frames=results(db)
        for name,frame in frames.items():
            frame.to_csv(name+'.csv',index=False,float_format='%.9f',lineterminator='\n')
        Path('checks.json').write_text(json.dumps(dict(mysql=db.server_info,rows={k:len(v) for k,v in frames.items()},
            comparisons=['490 role rows','980 actions','105 state rows','21 priority rows']),indent=2))
    with tempfile.TemporaryDirectory() as tmp:
        dest=Path(tmp)/'audit'
        shutil.copytree(root,dest,ignore=shutil.ignore_patterns('.git','archive','.venv','__pycache__','.env','secrets.toml'))
        try:
            os.chdir(dest)
            sql.run(exe,verify)
        finally:
            os.chdir(root)
        OUT.mkdir(parents=True,exist_ok=True)
        for f in [*(dest/(k+'.csv') for k in json.loads((dest/'checks.json').read_text())['rows']),dest/'checks.json']:
            shutil.copyfile(f,OUT/f.name)

if __name__=='__main__':
    run(Path(sys.argv[1]).resolve(strict=True))

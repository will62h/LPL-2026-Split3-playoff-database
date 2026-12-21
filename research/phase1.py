"""Offline Phase 1 staging. Run with python -m research.phase1 from the root."""
import csv
import hashlib
import json
import unicodedata
from pathlib import Path

OUT = Path('reports/phase1')
SCHEDULE = (('ban', 'FSFSFS'), ('pick', 'FSSFFS'), ('ban', 'SFSF'), ('pick', 'SFFS'))
ROLES = {'Top':'TOP', 'Jungle':'JUNGLE', 'Mid':'MID', 'Bot':'ADC', 'Support':'SUPPORT'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def normalize(name):
    require(isinstance(name, str) and name.strip(), 'empty champion')
    return unicodedata.normalize('NFC', ' '.join(name.split())).replace('’', "'").casefold()


def cid(name):
    return hashlib.sha256(normalize(name).encode()).hexdigest()


def unique(rows, key):
    result = {}
    for row in rows:
        k = key(row)
        require(k not in result, f'duplicate key {k}')
        result[k] = row
    return result


def read(name):
    with Path('data', name+'.csv').open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def inputs():
    def table(name, field):
        return unique(read('processed/'+name), lambda r:r[field])
    maps = read('raw/source_map')
    data = dict(games=table('games','Game_ID'), series=table('series','Series_ID'),
                teams=table('teams','Team_Abbreviation'), players=table('players','Player_Name'),
                stats=unique(read('processed/player_game_stats'),lambda r:(
                    r['PlayerGameStats_GameID'],r['PlayerGameStats_PlayerID'])),
                maps=unique(maps,lambda r:r['Game_ID']), cache={})
    unique(maps,lambda r:r['source_game_id'])
    require(data['games'].keys()==data['maps'].keys(), 'game mapping coverage')
    for file in sorted(Path('scripts/cache').glob('*.json')):
        raw = file.read_bytes()
        obj = json.loads(raw)
        require(obj['slug']==file.stem and obj['best_of']==5, 'snapshot identity or format')
        for g in obj['games']:
            key = g['game_id']
            require(key not in data['cache'], 'duplicate source game')
            data['cache'][key] = (g,file.as_posix(),hashlib.sha256(raw).hexdigest())
    require(set(data['cache'])=={r['source_game_id'] for r in maps}, 'source coverage')
    require(len({item[1] for item in data['cache'].values()})==12, 'snapshot coverage')
    require(len({key[1] for key in data['stats']})==41, 'appearance coverage')
    require([len(data[k]) for k in ('teams','players','series','games','stats')]==[8,41,12,49,490],
            'frozen baseline changed')
    return data


def parse(data, gid, prior):
    row = data['games'][gid]
    link = data['maps'][gid]
    sid = row['Game_SeriesID']
    series = data['series'][sid]
    g,path,digest = data['cache'][link['source_game_id']]
    require(link['Series_ID']==sid and link['match_url'].endswith('/'+Path(path).stem)
            and g['n']==int(row['Game_Number']) and g['patch']==link['patch']
            and g['duration_seconds']==int(row['Game_Duration']), 'source mapping mismatch')
    draft = g['draft']
    require(draft['is_complete'] and len(g['teams'])==2, 'incomplete draft')
    source = (gid,g['game_id'],link['match_url'],path,digest,g['patch'])
    lineups, facts, owners, labels = [], [], {}, {}
    for t in g['teams']:
        tid = data['teams'][t['team']['short']]['Team_ID']
        ps = unique(t['players'],lambda p:p['champion'])
        require(len(ps)==5 and {p['role'] for p in ps.values()}==set(ROLES), 'composition')
        require(len(t['picks'])==5 and set(t['picks'])==set(ps)
                and t['is_winner']==(tid==row['Game_WinnerTeamID'])
                and t['is_winner']==(g['winner']==t['side']), 'team mismatch')
        require(sum(p['kills'] for p in ps.values())==t['kills'] and
                sum(p['gold'] for p in ps.values())==t['gold'], 'team totals')
        damage = sum(p['damage'] for p in ps.values())
        matches = [s for s,key in zip('FS',('team1','team2')) if set(draft[key]['picks'])==set(ps)]
        require(len(matches)==1 and matches[0] not in owners, 'draft ownership')
        slot = matches[0]
        block = draft['team1' if slot=='F' else 'team2']
        require(block['bans']==t['bans'] and len(block['bans'])==len(block['picks'])==5, 'ban or pick count/order')
        require(block['roles']==[ps[c]['role'] for c in block['picks']], 'role assignment')
        if slot=='F':
            require(draft['first_pick'].removesuffix('.CN')==t['team']['name'], 'first pick')
        lineups.append((gid,tid,slot,t['side'],None,t['gold'],damage,t['kills']))
        owners[slot] = (tid,block,{})
        for c,p in ps.items():
            person = data['players'][p['name']]
            pid = person['Player_ID']
            require(person['Player_TeamID']==tid and person['Player_Position']==ROLES[p['role']], 'roster')
            stat = data['stats'][gid,pid]
            require(stat['PlayerGameStats_ChampionPlayed']==c and all(
                int(stat['PlayerGameStats_'+field])==p[field.lower()] for field in ['Kills','Deaths','Assists','CS']),
                'player-game mismatch')
            require(abs(float(stat['PlayerGameStats_DamageSharePct'])-100*p['damage']/damage)<0.011,'damage share')
            kp = round(100*(p['kills']+p['assists'])/t['kills'],6) if t['kills'] else None
            facts.append((gid,pid,tid,p['role'],p['gold'],p['damage'],kp))
            owners[slot][2][c] = pid
    require({x[1] for x in lineups}=={series['Series_Team1ID'],series['Series_Team2ID']}
            and {x[3] for x in lineups}=={1,2}, 'team or side references')
    actions, picks = [], set()
    for kind, slots in SCHEDULE:
        for slot in slots:
            tid,block,players = owners[slot]
            pos = sum(a[1]==tid and a[2]==kind for a in actions)+1
            c = block[kind+'s'][pos-1]
            key = cid(c)
            require(key not in labels, 'duplicate action champion')
            require(key not in prior, 'prior pick under Fearless scenario')
            labels[key] = c
            if kind=='pick':
                picks.add(key)
            actions.append((gid,tid,kind,pos,key,players[c] if kind=='pick' else None,len(actions)+1))
    return source,lineups,facts,actions,labels,picks


def stage(data):
    tables = {k:[] for k in ['P1Champion','P1Source','P1Team','P1Player','P1Action']}
    names, issues = {}, []
    for sid in sorted(data['series'],key=int):
        prior, batch = set(), []
        games = sorted((int(r['Game_Number']),gid) for gid,r in data['games'].items() if r['Game_SeriesID']==sid)
        gid = None
        try:
            require(3<=len(games)<=5 and [n for n,_ in games]==list(range(1,len(games)+1)), 'series order')
            wins = [data['games'][i]['Game_WinnerTeamID'] for _,i in games]
            require(wins.count(wins[-1])==3 and wins[-1]==data['series'][sid]['Series_WinnerTeamID'],
                    'series outcome')
            local = names.copy()
            for _,gid in games:
                source,teams,players,actions,labels,picks = parse(data,gid,prior)
                for key,name in labels.items():
                    require(local.setdefault(key,name)==name, 'unreviewed name collision')
                prior.update(picks)
                batch.append(([source],teams,players,actions))
        except (KeyError, ValueError, TypeError, IndexError, AttributeError, ZeroDivisionError) as error:
            issues.append(dict(series=sid,game=gid,reason=str(error)))
            continue
        names = local
        for group in batch:
            for key,rows in zip(list(tables)[1:],group):
                tables[key].extend(rows)
    tables['P1Champion'] = sorted(names.items())
    return tables,issues


FIELDS = {
    'P1Champion':'champion_id champion_name',
    'P1Source':'game_id source_id match_url snapshot_path snapshot_sha256 patch_label',
    'P1Team':'game_id team_id selection_slot source_side map_color team_gold team_damage team_kills',
    'P1Player':'game_id player_id team_id source_role gold_earned damage kp_pct',
    'P1Action':'game_id team_id action_kind source_position champion_id player_id modeled_step'
}


def run(out=OUT):
    out.mkdir(parents=True,exist_ok=True)
    try:
        tables,issues = stage(inputs())
    except (KeyError,ValueError,TypeError,OSError,AttributeError,csv.Error) as exc:
        tables,issues = {},[dict(series=None,game=None,reason=str(exc))]
    summary = dict(counts={k:len(v) for k,v in tables.items()},quarantine=issues,
                   publishable=not issues)
    if not issues:
        actions = tables['P1Action']
        summary['inventory'] = {
            'distinct_players':len({r[1] for r in tables['P1Player']}),
            'distinct_teams':len({r[1] for r in tables['P1Team']}),
            'snapshots':len({r[3] for r in tables['P1Source']}),
            'patches':sorted({r[5] for r in tables['P1Source']}),
            'distinct_picks':len({r[4] for r in actions if r[2]=='pick'}),
            'distinct_bans':len({r[4] for r in actions if r[2]=='ban'}),
            'missing_kp':sum(r[-1] is None for r in tables['P1Player']),
            'missing_map_color':sum(r[4] is None for r in tables['P1Team']),
            'first_slot_source_side_2':sum(r[2]=='F' and r[3]==2 for r in tables['P1Team'])
        }
    (out/'audit.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf8')
    if issues:
        raise ValueError('Batch quarantined. Ignore any previous CSVs. See audit.json')
    for table,rows in tables.items():
        with (out/(table+'.csv')).open('w',encoding='utf8',newline='') as f:
            w = csv.writer(f,lineterminator='\n')
            w.writerow(FIELDS[table].split())
            w.writerows(rows)
    return summary


if __name__=='__main__':
    print(run())

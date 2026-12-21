CREATE SQL SECURITY INVOKER VIEW v2_roles AS
SELECT g.Game_SeriesID series_id, g.Game_Number game_no, g.Game_ID game_id,
 t.team_id, t.selection_slot, t.map_color, p.player_id, p.source_role,
 a.champion_id, c.champion_name, a.modeled_step, g.Game_WinnerTeamID=t.team_id won,
 60.0*p.damage/g.Game_Duration dpm, 60.0*p.gold_earned/g.Game_Duration gpm,
 60.0*s.PlayerGameStats_CS/g.Game_Duration cspm, p.kp_pct,
 100.0*p.damage/NULLIF(t.team_damage,0) damage_pct,
 100.0*p.gold_earned/NULLIF(t.team_gold,0) gold_pct
FROM P1Player p JOIN P1Team t USING(game_id,team_id)
JOIN P1Action a USING(game_id,team_id,player_id)
JOIN P1Champion c USING(champion_id)
JOIN Game g ON g.Game_ID=p.game_id
JOIN PlayerGameStats s ON s.PlayerGameStats_GameID=p.game_id AND s.PlayerGameStats_PlayerID=p.player_id;

CREATE SQL SECURITY INVOKER VIEW v2_mid AS
SELECT m.*, j.champion_name jungle, j.player_id jungler_id, o.champion_name opponent_pick,
 o.player_id opponent_id, m.modeled_step>o.modeled_step later_lock
FROM v2_roles m JOIN v2_roles j ON j.game_id=m.game_id AND j.team_id=m.team_id AND j.source_role='Jungle'
JOIN v2_roles o ON o.game_id=m.game_id AND o.team_id<>m.team_id AND o.source_role='Mid'
WHERE m.source_role='Mid';

CREATE SQL SECURITY INVOKER VIEW v2_opportunities AS
SELECT m.game_id,m.team_id,c.champion_id,m.champion_id=c.champion_id chosen
FROM v2_mid m CROSS JOIN P1Champion c
WHERE NOT EXISTS (
 SELECT 1 FROM P1Action a JOIN Game g ON a.game_id=g.Game_ID
 WHERE a.champion_id=c.champion_id AND g.Game_SeriesID=m.series_id
 AND ((g.Game_Number<m.game_no AND a.action_kind='pick')
 OR (a.game_id=m.game_id AND a.modeled_step<m.modeled_step)));

CREATE SQL SECURITY INVOKER VIEW v2_priority AS
SELECT c.champion_name, d.picks_all, d.bans_all, d.presence_games,
 x.mid_picks,x.opportunities,x.mid_picks/NULLIF(x.opportunities,0) conditional_rate
FROM P1Champion c JOIN (
 SELECT champion_id,SUM(action_kind='pick') picks_all,SUM(action_kind='ban') bans_all,
 COUNT(DISTINCT game_id) presence_games FROM P1Action GROUP BY champion_id
) d USING(champion_id) LEFT JOIN (
 SELECT champion_id,SUM(chosen) mid_picks,COUNT(*) opportunities FROM v2_opportunities GROUP BY champion_id
) x USING(champion_id);

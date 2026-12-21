SELECT * FROM v2_priority ORDER BY mid_picks DESC,champion_name;
SELECT champion_name,COUNT(*) n,SUM(won) wins,AVG(dpm) dpm FROM v2_mid GROUP BY champion_name;
SELECT champion_name,opponent_pick,COUNT(*) n,SUM(won) wins FROM v2_mid GROUP BY champion_name,opponent_pick;
SELECT game_no,champion_name,COUNT(*) n FROM v2_mid GROUP BY game_no,champion_name;
SELECT player_id,COUNT(*) n,AVG(dpm),AVG(gpm),AVG(kp_pct),COUNT(kp_pct) kp_n FROM v2_mid GROUP BY player_id;
SELECT player_id,series_id,COUNT(*) n,SUM(won),AVG(dpm) FROM v2_mid GROUP BY player_id,series_id;
SELECT champion_name,jungle,COUNT(*) n,SUM(won) FROM v2_mid GROUP BY champion_name,jungle;
SELECT team_id,selection_slot,COUNT(*) n,AVG(later_lock),AVG(modeled_step<=12) FROM v2_mid GROUP BY team_id,selection_slot;
SELECT map_color,COUNT(*) n,AVG(later_lock) FROM v2_mid WHERE map_color IS NOT NULL GROUP BY map_color;

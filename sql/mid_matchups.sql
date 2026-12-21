SELECT a.champion, b.champion AS opponent, COUNT(*) AS games, SUM(a.win) AS wins
FROM vw_research_mid a JOIN vw_research_mid b
ON a.game_id = b.game_id AND a.player_id <> b.player_id
GROUP BY a.champion, b.champion
ORDER BY games DESC, a.champion, b.champion;

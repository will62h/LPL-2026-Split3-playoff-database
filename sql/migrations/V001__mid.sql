CREATE SQL SECURITY INVOKER VIEW vw_research_mid AS
SELECT g.Game_ID AS game_id, g.Game_SeriesID AS series_id, g.Game_Number AS game_number,
       p.Player_ID AS player_id, p.Player_Name AS player_name,
       s.PlayerGameStats_ChampionPlayed AS champion,
       (p.Player_TeamID = g.Game_WinnerTeamID) AS win,
       60.0 * s.PlayerGameStats_CS / NULLIF(g.Game_Duration,0) AS cspm,
       s.PlayerGameStats_DamageSharePct AS damage_pct
FROM PlayerGameStats s
JOIN Player p ON p.Player_ID = s.PlayerGameStats_PlayerID
JOIN Game g ON g.Game_ID = s.PlayerGameStats_GameID
WHERE p.Player_Position = 'MID';

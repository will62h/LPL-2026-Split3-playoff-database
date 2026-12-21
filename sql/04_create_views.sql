USE `lpl_playoffs`;

CREATE SQL SECURITY INVOKER VIEW `vw_01_TeamRoster` AS
SELECT t.Team_ID, t.Team_Name, t.Team_Abbreviation,
       p.Player_ID, p.Player_Name, p.Player_Position,
       p.Player_BirthDate, p.Player_Nationality, p.Player_DebutYear
FROM `Player` AS p
JOIN `Team` AS t ON t.Team_ID = p.Player_TeamID;

CREATE SQL SECURITY INVOKER VIEW `vw_02_SeriesGames` AS
SELECT s.Series_ID, s.Series_Date, s.Series_Status,
       g.Game_ID, g.Game_Number, g.Game_Duration,
       ROUND(g.Game_Duration / 60.0, 2) AS Duration_Minutes,
       g.Game_WinnerTeamID, g.Game_Status
FROM `Series` AS s
JOIN `Game` AS g ON g.Game_SeriesID = s.Series_ID;

CREATE SQL SECURITY INVOKER VIEW `vw_03_PlayerGamePerformance` AS
SELECT p.Player_ID, p.Player_Name, p.Player_Position,
       ps.PlayerGameStats_GameID AS Game_ID,
       ps.PlayerGameStats_ChampionPlayed AS Champion,
       ps.PlayerGameStats_Kills AS Kills,
       ps.PlayerGameStats_Deaths AS Deaths,
       ps.PlayerGameStats_Assists AS Assists,
       ps.PlayerGameStats_CS AS CS,
       ps.PlayerGameStats_DamageSharePct AS DamageSharePct
FROM `Player` AS p
JOIN `PlayerGameStats` AS ps ON ps.PlayerGameStats_PlayerID = p.Player_ID;

CREATE SQL SECURITY INVOKER VIEW `vw_04_GameCombatSummary` AS
SELECT g.Game_ID, g.Game_SeriesID, g.Game_Number, g.Game_Duration,
       COUNT(*) AS Player_Appearances,
       SUM(ps.PlayerGameStats_Kills) AS Total_Kills,
       SUM(ps.PlayerGameStats_Deaths) AS Total_Deaths,
       ROUND(AVG(ps.PlayerGameStats_CS), 2) AS Average_CS
FROM `Game` AS g
JOIN `PlayerGameStats` AS ps ON ps.PlayerGameStats_GameID = g.Game_ID
WHERE g.Game_Status = 'Completed'
GROUP BY g.Game_ID, g.Game_SeriesID, g.Game_Number, g.Game_Duration;

CREATE SQL SECURITY INVOKER VIEW `vw_05_SeriesResults` AS
SELECT s.Series_ID, s.Series_Date,
       t1.Team_Name AS Team1, t2.Team_Name AS Team2,
       tw.Team_Name AS Series_Winner,
       SUM(CASE WHEN g.Game_Status = 'Completed' AND g.Game_WinnerTeamID = s.Series_Team1ID THEN 1 ELSE 0 END) AS Team1_Wins,
       SUM(CASE WHEN g.Game_Status = 'Completed' AND g.Game_WinnerTeamID = s.Series_Team2ID THEN 1 ELSE 0 END) AS Team2_Wins,
       CONCAT(
         SUM(CASE WHEN g.Game_Status = 'Completed' AND g.Game_WinnerTeamID = s.Series_Team1ID THEN 1 ELSE 0 END),
         '-',
         SUM(CASE WHEN g.Game_Status = 'Completed' AND g.Game_WinnerTeamID = s.Series_Team2ID THEN 1 ELSE 0 END)
       ) AS Series_Score,
       s.Series_Status
FROM `Series` AS s
JOIN `Team` AS t1 ON t1.Team_ID = s.Series_Team1ID
JOIN `Team` AS t2 ON t2.Team_ID = s.Series_Team2ID
LEFT JOIN `Team` AS tw ON tw.Team_ID = s.Series_WinnerTeamID
LEFT JOIN `Game` AS g ON g.Game_SeriesID = s.Series_ID
GROUP BY s.Series_ID, s.Series_Date, s.Series_Team1ID, s.Series_Team2ID,
         t1.Team_Name, t2.Team_Name, tw.Team_Name, s.Series_Status;

CREATE SQL SECURITY INVOKER VIEW `vw_06_PlayerAverages` AS
SELECT p.Player_ID, p.Player_Name, p.Player_Position,
       COUNT(*) AS Games_Played,
       ROUND(AVG(ps.PlayerGameStats_Kills), 2) AS Average_Kills,
       ROUND(AVG(ps.PlayerGameStats_Deaths), 2) AS Average_Deaths,
       ROUND(AVG(ps.PlayerGameStats_Assists), 2) AS Average_Assists,
       ROUND(AVG(ps.PlayerGameStats_CS), 2) AS Average_CS,
       ROUND((SUM(ps.PlayerGameStats_Kills) + SUM(ps.PlayerGameStats_Assists)) /
             NULLIF(SUM(ps.PlayerGameStats_Deaths), 0), 2) AS Aggregate_KDA,
       ROUND(AVG(ps.PlayerGameStats_DamageSharePct), 2) AS Average_DamageSharePct
FROM `Player` AS p
JOIN `PlayerGameStats` AS ps ON ps.PlayerGameStats_PlayerID = p.Player_ID
JOIN `Game` AS g ON g.Game_ID = ps.PlayerGameStats_GameID
WHERE g.Game_Status = 'Completed'
GROUP BY p.Player_ID, p.Player_Name, p.Player_Position;

CREATE SQL SECURITY INVOKER VIEW `vw_07_ChampionSummary` AS
SELECT ps.PlayerGameStats_ChampionPlayed AS Champion,
       COUNT(*) AS Picks,
       SUM(CASE WHEN p.Player_TeamID = g.Game_WinnerTeamID THEN 1 ELSE 0 END) AS Wins,
       ROUND(100.0 * SUM(CASE WHEN p.Player_TeamID = g.Game_WinnerTeamID THEN 1 ELSE 0 END) / COUNT(*), 2) AS WinRatePct,
       ROUND(AVG(ps.PlayerGameStats_Kills), 2) AS Average_Kills,
       ROUND(AVG(ps.PlayerGameStats_CS), 2) AS Average_CS
FROM `PlayerGameStats` AS ps
JOIN `Player` AS p ON p.Player_ID = ps.PlayerGameStats_PlayerID
JOIN `Game` AS g ON g.Game_ID = ps.PlayerGameStats_GameID
WHERE g.Game_Status = 'Completed'
GROUP BY ps.PlayerGameStats_ChampionPlayed;

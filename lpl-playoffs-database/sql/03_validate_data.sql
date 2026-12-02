-- Run in the SAME connection immediately after 02_seed_data.sql.
-- Do not create views while the import transaction is still open (DDL commits).
-- A00: expected counts. All rows should show PASS.
USE `lpl_playoffs`;
SELECT 'Team' AS Table_Name, COUNT(*) AS Actual_Rows, 8 AS Expected_Rows,
       CASE WHEN COUNT(*) = 8 THEN 'PASS: real-case exception to 10 rows' ELSE 'FAIL' END AS Result FROM `Team`
UNION ALL SELECT 'Player', COUNT(*), 41, CASE WHEN COUNT(*) = 41 THEN 'PASS' ELSE 'FAIL' END FROM `Player`
UNION ALL SELECT 'Series', COUNT(*), 12, CASE WHEN COUNT(*) = 12 THEN 'PASS' ELSE 'FAIL' END FROM `Series`
UNION ALL SELECT 'Game', COUNT(*), 49, CASE WHEN COUNT(*) = 49 THEN 'PASS' ELSE 'FAIL' END FROM `Game`
UNION ALL SELECT 'PlayerGameStats', COUNT(*), 490, CASE WHEN COUNT(*) = 490 THEN 'PASS' ELSE 'FAIL' END FROM `PlayerGameStats`;

-- A01-A08: integrity diagnostics. Each SELECT must return ZERO rows.
-- A01: a game's winner must be a participant in its parent series.
SELECT g.Game_ID, g.Game_WinnerTeamID, s.Series_Team1ID, s.Series_Team2ID
FROM `Game` AS g JOIN `Series` AS s ON s.Series_ID = g.Game_SeriesID
WHERE g.Game_WinnerTeamID IS NOT NULL
  AND g.Game_WinnerTeamID NOT IN (s.Series_Team1ID, s.Series_Team2ID);

-- A02: each appearance must belong to a team in the parent series.
SELECT ps.PlayerGameStats_PlayerID, ps.PlayerGameStats_GameID
FROM `PlayerGameStats` AS ps
JOIN `Player` AS p ON p.Player_ID = ps.PlayerGameStats_PlayerID
JOIN `Game` AS g ON g.Game_ID = ps.PlayerGameStats_GameID
JOIN `Series` AS s ON s.Series_ID = g.Game_SeriesID
WHERE p.Player_TeamID NOT IN (s.Series_Team1ID, s.Series_Team2ID);

-- A03: completed games require 10 distinct players and exactly 5 per team.
SELECT g.Game_ID, COUNT(ps.PlayerGameStats_PlayerID) AS Players,
       SUM(CASE WHEN p.Player_TeamID = s.Series_Team1ID THEN 1 ELSE 0 END) AS Team1_Players,
       SUM(CASE WHEN p.Player_TeamID = s.Series_Team2ID THEN 1 ELSE 0 END) AS Team2_Players
FROM `Game` AS g
JOIN `Series` AS s ON s.Series_ID = g.Game_SeriesID
LEFT JOIN `PlayerGameStats` AS ps ON ps.PlayerGameStats_GameID = g.Game_ID
LEFT JOIN `Player` AS p ON p.Player_ID = ps.PlayerGameStats_PlayerID
WHERE g.Game_Status = 'Completed'
GROUP BY g.Game_ID
HAVING COUNT(ps.PlayerGameStats_PlayerID) <> 10
    OR SUM(CASE WHEN p.Player_TeamID = s.Series_Team1ID THEN 1 ELSE 0 END) <> 5
    OR SUM(CASE WHEN p.Player_TeamID = s.Series_Team2ID THEN 1 ELSE 0 END) <> 5;

-- A04: completed games require complete basic performance and valid duration.
SELECT g.Game_ID, ps.PlayerGameStats_PlayerID
FROM `Game` AS g
LEFT JOIN `PlayerGameStats` AS ps ON ps.PlayerGameStats_GameID = g.Game_ID
WHERE g.Game_Status = 'Completed'
  AND (g.Game_WinnerTeamID IS NULL OR g.Game_Duration IS NULL OR g.Game_Duration <= 0
       OR ps.PlayerGameStats_PlayerID IS NULL
       OR ps.PlayerGameStats_ChampionPlayed IS NULL
       OR CHAR_LENGTH(TRIM(ps.PlayerGameStats_ChampionPlayed)) = 0
       OR ps.PlayerGameStats_Kills IS NULL OR ps.PlayerGameStats_Deaths IS NULL
       OR ps.PlayerGameStats_Assists IS NULL OR ps.PlayerGameStats_CS IS NULL);

-- A05: completed BO5 series require 3..5 completed, consecutively numbered games
-- and exactly 3 wins by their declared winner, fewer than 3 by the opponent.
SELECT s.Series_ID
FROM `Series` AS s LEFT JOIN `Game` AS g ON g.Game_SeriesID = s.Series_ID
WHERE s.Series_Status = 'Completed'
GROUP BY s.Series_ID, s.Series_WinnerTeamID
HAVING COUNT(g.Game_ID) NOT BETWEEN 3 AND 5
    OR MIN(g.Game_Number) <> 1 OR MAX(g.Game_Number) <> COUNT(g.Game_ID)
    OR SUM(CASE WHEN g.Game_Status = 'Completed' THEN 1 ELSE 0 END) <> COUNT(g.Game_ID)
    OR SUM(CASE WHEN g.Game_WinnerTeamID = s.Series_WinnerTeamID THEN 1 ELSE 0 END) <> 3
    OR SUM(CASE WHEN g.Game_WinnerTeamID <> s.Series_WinnerTeamID THEN 1 ELSE 0 END) >= 3;

-- A06: a BO5 must stop once either team earns its third win.
SELECT later.Game_ID, later.Game_SeriesID
FROM `Game` AS later JOIN `Game` AS earlier
  ON earlier.Game_SeriesID = later.Game_SeriesID AND earlier.Game_Number < later.Game_Number
WHERE earlier.Game_Status = 'Completed'
GROUP BY later.Game_ID, later.Game_SeriesID, earlier.Game_WinnerTeamID
HAVING COUNT(*) >= 3;

-- A07: completed game damage shares total 100% per team within rounding tolerance.
SELECT g.Game_ID, p.Player_TeamID, SUM(ps.PlayerGameStats_DamageSharePct) AS DamageSharePct
FROM `PlayerGameStats` AS ps
JOIN `Player` AS p ON p.Player_ID = ps.PlayerGameStats_PlayerID
JOIN `Game` AS g ON g.Game_ID = ps.PlayerGameStats_GameID
WHERE g.Game_Status = 'Completed'
GROUP BY g.Game_ID, p.Player_TeamID
HAVING COUNT(ps.PlayerGameStats_DamageSharePct) = 5
   AND ABS(SUM(ps.PlayerGameStats_DamageSharePct) - 100.00) > 0.03;

-- A08: completed-game dates must belong to the 12-series selected playoff scope.
SELECT g.Game_ID, s.Series_Date
FROM `Game` AS g JOIN `Series` AS s ON s.Series_ID = g.Game_SeriesID
WHERE s.Series_Date < '2026-08-29' OR s.Series_Date > '2026-09-13';

-- A09: optional/uncertain biography fields. Nonzero counts are expected and documented.
SELECT 'Team_FoundedYear' AS Field_Name, SUM(Team_FoundedYear IS NULL) AS Missing FROM `Team`
UNION ALL SELECT 'Team_HeadquartersCity', SUM(Team_HeadquartersCity IS NULL) FROM `Team`
UNION ALL SELECT 'Player_BirthDate', SUM(Player_BirthDate IS NULL) FROM `Player`
UNION ALL SELECT 'Player_Nationality', SUM(Player_Nationality IS NULL) FROM `Player`
UNION ALL SELECT 'Player_DebutYear', SUM(Player_DebutYear IS NULL) FROM `Player`;

-- If A00 is all PASS and A01-A08 are empty, manually run COMMIT;
-- Otherwise run ROLLBACK; and investigate before running any DDL/view script.

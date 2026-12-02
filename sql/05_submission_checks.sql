-- Run after the seed data is COMMITTED and all seven views are created.
USE `lpl_playoffs`;
SELECT DATABASE() AS Database_Location, VERSION() AS Server_Version;
DESCRIBE `Team`;
DESCRIBE `Player`;
DESCRIBE `Series`;
DESCRIBE `Game`;
DESCRIBE `PlayerGameStats`;
-- MySQL DESCRIBE displays primary keys as PRI (not the rubric's prose 'PK').
-- Non-primary foreign-key columns should appear as MUL. The linking PK/FKs
-- appear as PRI; its GameID also has a separate supporting index.
SHOW CREATE TABLE `Player`;
SHOW CREATE TABLE `Series`;
SHOW CREATE TABLE `Game`;
SHOW CREATE TABLE `PlayerGameStats`;

SELECT TABLE_NAME, COLUMN_NAME, CONSTRAINT_NAME,
       REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
FROM information_schema.KEY_COLUMN_USAGE
WHERE TABLE_SCHEMA = DATABASE() AND REFERENCED_TABLE_NAME IS NOT NULL
ORDER BY TABLE_NAME, CONSTRAINT_NAME, ORDINAL_POSITION;

SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY, EXTRA
FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE()
  AND TABLE_NAME IN ('Team','Player','Series','Game','PlayerGameStats')
ORDER BY TABLE_NAME, ORDINAL_POSITION;

SELECT TABLE_NAME
FROM information_schema.VIEWS
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME LIKE 'vw\_0%'
ORDER BY TABLE_NAME;

-- Seven result sets to inspect/screenshot; do not rely on view row order.
SELECT * FROM `vw_01_TeamRoster` ORDER BY Team_Abbreviation, Player_Position, Player_Name;
SELECT * FROM `vw_02_SeriesGames` ORDER BY Series_Date, Series_ID, Game_Number;
SELECT * FROM `vw_03_PlayerGamePerformance` ORDER BY Game_ID, Player_ID;
SELECT * FROM `vw_04_GameCombatSummary` ORDER BY Game_ID;
SELECT * FROM `vw_05_SeriesResults` ORDER BY Series_Date, Series_ID;
SELECT * FROM `vw_06_PlayerAverages` ORDER BY Average_Kills DESC, Games_Played DESC, Player_ID;
SELECT * FROM `vw_07_ChampionSummary` ORDER BY Picks DESC, WinRatePct DESC, Champion;

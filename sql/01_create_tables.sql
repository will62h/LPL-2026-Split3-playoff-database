-- LIS 464 | Sheng Huang (William) | LPL 2026 Split 3 main playoffs
-- Target: MySQL 8.0.16+ / InnoDB. Exactly four entities + one linking table.
-- Run once in an empty project schema. Existing objects cause an error.
-- No DROP/TRUNCATE, no disabled foreign-key checks, no replacement of user data.
USE `lpl_playoffs`;
SET NAMES utf8mb4;

CREATE TABLE `Team` (
    `Team_ID` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `Team_Name` VARCHAR(80) NOT NULL,
    `Team_Abbreviation` VARCHAR(10) NOT NULL,
    `Team_FoundedYear` SMALLINT UNSIGNED NULL DEFAULT NULL,
    `Team_HeadquartersCity` VARCHAR(80) NULL DEFAULT NULL,
    `Team_IsActive` BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT `pk_Team` PRIMARY KEY (`Team_ID`),
    CONSTRAINT `uq_Team_Abbreviation` UNIQUE (`Team_Abbreviation`),
    CONSTRAINT `ck_Team_Name` CHECK (CHAR_LENGTH(TRIM(`Team_Name`)) > 0),
    CONSTRAINT `ck_Team_Abbreviation` CHECK (CHAR_LENGTH(TRIM(`Team_Abbreviation`)) > 0),
    CONSTRAINT `ck_Team_FoundedYear` CHECK (`Team_FoundedYear` BETWEEN 1000 AND 2026),
    CONSTRAINT `ck_Team_IsActive` CHECK (`Team_IsActive` IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `Player` (
    `Player_ID` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `Player_Name` VARCHAR(80) NOT NULL,
    `Player_Position` ENUM('TOP','JUNGLE','MID','ADC','SUPPORT') NOT NULL,
    `Player_TeamID` INT UNSIGNED NOT NULL,
    `Player_BirthDate` DATE NULL DEFAULT NULL,
    `Player_Nationality` VARCHAR(80) NULL DEFAULT NULL,
    `Player_DebutYear` SMALLINT UNSIGNED NULL DEFAULT NULL,
    CONSTRAINT `pk_Player` PRIMARY KEY (`Player_ID`),
    INDEX `ix_Player_TeamID` (`Player_TeamID`),
    CONSTRAINT `fk_Player_Team` FOREIGN KEY (`Player_TeamID`) REFERENCES `Team` (`Team_ID`),
    CONSTRAINT `ck_Player_Name` CHECK (CHAR_LENGTH(TRIM(`Player_Name`)) > 0),
    CONSTRAINT `ck_Player_Position` CHECK (`Player_Position` IN ('TOP','JUNGLE','MID','ADC','SUPPORT')),
    CONSTRAINT `ck_Player_BirthDate` CHECK (`Player_BirthDate` BETWEEN '1900-01-01' AND '2026-09-13'),
    CONSTRAINT `ck_Player_DebutYear` CHECK (`Player_DebutYear` BETWEEN 1000 AND 2026),
    CONSTRAINT `ck_Player_DebutAfterBirth` CHECK (`Player_DebutYear` >= YEAR(`Player_BirthDate`)),
    CONSTRAINT `ck_Player_Nationality` CHECK (`Player_Nationality` IS NULL OR CHAR_LENGTH(TRIM(`Player_Nationality`)) > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `Series` (
    `Series_ID` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `Series_Date` DATE NOT NULL,
    `Series_Team1ID` INT UNSIGNED NOT NULL,
    `Series_Team2ID` INT UNSIGNED NOT NULL,
    `Series_WinnerTeamID` INT UNSIGNED NULL DEFAULT NULL,
    `Series_Status` ENUM('Scheduled','InProgress','Completed','Cancelled') NOT NULL DEFAULT 'Scheduled',
    CONSTRAINT `pk_Series` PRIMARY KEY (`Series_ID`),
    INDEX `ix_Series_Team1ID` (`Series_Team1ID`),
    INDEX `ix_Series_Team2ID` (`Series_Team2ID`),
    INDEX `ix_Series_WinnerTeamID` (`Series_WinnerTeamID`),
    CONSTRAINT `fk_Series_Team1` FOREIGN KEY (`Series_Team1ID`) REFERENCES `Team` (`Team_ID`),
    CONSTRAINT `fk_Series_Team2` FOREIGN KEY (`Series_Team2ID`) REFERENCES `Team` (`Team_ID`),
    CONSTRAINT `fk_Series_Winner` FOREIGN KEY (`Series_WinnerTeamID`) REFERENCES `Team` (`Team_ID`),
    CONSTRAINT `ck_Series_DifferentTeams` CHECK (`Series_Team1ID` <> `Series_Team2ID`),
    CONSTRAINT `ck_Series_EligibleWinner` CHECK (`Series_WinnerTeamID` IS NULL OR `Series_WinnerTeamID` IN (`Series_Team1ID`,`Series_Team2ID`)),
    CONSTRAINT `ck_Series_CompletedWinner` CHECK (`Series_Status` <> 'Completed' OR `Series_WinnerTeamID` IS NOT NULL),
    CONSTRAINT `ck_Series_Status` CHECK (`Series_Status` IN ('Scheduled','InProgress','Completed','Cancelled')),
    CONSTRAINT `ck_Series_Date` CHECK (`Series_Date` BETWEEN '2026-08-29' AND '2026-09-13')
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `Game` (
    `Game_ID` INT UNSIGNED NOT NULL AUTO_INCREMENT,
    `Game_SeriesID` INT UNSIGNED NOT NULL,
    `Game_Number` INT UNSIGNED NOT NULL,
    `Game_WinnerTeamID` INT UNSIGNED NULL DEFAULT NULL,
    `Game_Duration` INT UNSIGNED NULL DEFAULT NULL,
    `Game_Status` ENUM('Scheduled','InProgress','Completed','Cancelled') NOT NULL DEFAULT 'Scheduled',
    CONSTRAINT `pk_Game` PRIMARY KEY (`Game_ID`),
    CONSTRAINT `uq_Game_Series_Number` UNIQUE (`Game_SeriesID`,`Game_Number`),
    INDEX `ix_Game_WinnerTeamID` (`Game_WinnerTeamID`),
    CONSTRAINT `fk_Game_Series` FOREIGN KEY (`Game_SeriesID`) REFERENCES `Series` (`Series_ID`),
    CONSTRAINT `fk_Game_Winner` FOREIGN KEY (`Game_WinnerTeamID`) REFERENCES `Team` (`Team_ID`),
    CONSTRAINT `ck_Game_Number` CHECK (`Game_Number` BETWEEN 1 AND 5),
    CONSTRAINT `ck_Game_Duration` CHECK (`Game_Duration` > 0),
    CONSTRAINT `ck_Game_Completed` CHECK (`Game_Status` <> 'Completed' OR (`Game_WinnerTeamID` IS NOT NULL AND `Game_Duration` IS NOT NULL AND `Game_Duration` > 0)),
    CONSTRAINT `ck_Game_Status` CHECK (`Game_Status` IN ('Scheduled','InProgress','Completed','Cancelled'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE `PlayerGameStats` (
    `PlayerGameStats_PlayerID` INT UNSIGNED NOT NULL,
    `PlayerGameStats_GameID` INT UNSIGNED NOT NULL,
    `PlayerGameStats_ChampionPlayed` VARCHAR(40) NOT NULL,
    `PlayerGameStats_Kills` INT UNSIGNED NULL DEFAULT NULL,
    `PlayerGameStats_Deaths` INT UNSIGNED NULL DEFAULT NULL,
    `PlayerGameStats_Assists` INT UNSIGNED NULL DEFAULT NULL,
    `PlayerGameStats_CS` INT UNSIGNED NULL DEFAULT NULL,
    `PlayerGameStats_DamageSharePct` DECIMAL(5,2) NULL DEFAULT NULL,
    CONSTRAINT `pk_PlayerGameStats` PRIMARY KEY (`PlayerGameStats_PlayerID`,`PlayerGameStats_GameID`),
    INDEX `ix_PlayerGameStats_GameID` (`PlayerGameStats_GameID`),
    CONSTRAINT `fk_PlayerGameStats_Player` FOREIGN KEY (`PlayerGameStats_PlayerID`) REFERENCES `Player` (`Player_ID`),
    CONSTRAINT `fk_PlayerGameStats_Game` FOREIGN KEY (`PlayerGameStats_GameID`) REFERENCES `Game` (`Game_ID`),
    CONSTRAINT `ck_PlayerGameStats_Champion` CHECK (CHAR_LENGTH(TRIM(`PlayerGameStats_ChampionPlayed`)) > 0),
    CONSTRAINT `ck_PlayerGameStats_Kills` CHECK (`PlayerGameStats_Kills` >= 0),
    CONSTRAINT `ck_PlayerGameStats_Deaths` CHECK (`PlayerGameStats_Deaths` >= 0),
    CONSTRAINT `ck_PlayerGameStats_Assists` CHECK (`PlayerGameStats_Assists` >= 0),
    CONSTRAINT `ck_PlayerGameStats_CS` CHECK (`PlayerGameStats_CS` >= 0),
    CONSTRAINT `ck_PlayerGameStats_DamageShare` CHECK (`PlayerGameStats_DamageSharePct` BETWEEN 0.00 AND 100.00)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Cross-table rules (eligible game winner, 10 players/game, 5 per team,
-- matching series/game results) are audited in 03_validate_data.sql.
-- These rules are NOT fully enforced by the foreign keys or CHECKs above.
-- Series_Score is derived in a view and is intentionally not stored.

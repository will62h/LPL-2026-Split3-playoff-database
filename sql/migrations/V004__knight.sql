USE lpl_playoffs;
CREATE TABLE IF NOT EXISTS KnightCheckpoint (
 game INT UNSIGNED NOT NULL,
 player_id INT UNSIGNED NOT NULL,
 minute_mark TINYINT NOT NULL,
 playback VARCHAR(5),
 knight_cs SMALLINT UNSIGNED,
 other_cs SMALLINT UNSIGNED,
 hud VARCHAR(12),
 quality VARCHAR(16) NOT NULL,
 gd INT,
 xpd INT,
 link VARCHAR(255),
 PRIMARY KEY(game,minute_mark),
 FOREIGN KEY(player_id,game) REFERENCES PlayerGameStats(PlayerGameStats_PlayerID,PlayerGameStats_GameID),
 CHECK (player_id=22 AND minute_mark IN (20,25)),
 CHECK ((quality='integer' AND gd IS NOT NULL AND hud IS NOT NULL)
     OR (quality='rounded' AND gd IS NULL AND hud IS NOT NULL)
     OR (quality IN ('ended','replay','combat') AND gd IS NULL AND hud IS NULL)),
 CHECK ((quality IN ('integer','rounded') AND knight_cs IS NOT NULL AND other_cs IS NOT NULL)
     OR (quality IN ('ended','replay','combat') AND knight_cs IS NULL AND other_cs IS NULL))
) CHARACTER SET utf8mb4;
CREATE TABLE IF NOT EXISTS KnightObservation (
 game INT UNSIGNED NOT NULL,
 player_id INT UNSIGNED NOT NULL,
 game_clock VARCHAR(5) NOT NULL,
 playback VARCHAR(5) NOT NULL,
 kind VARCHAR(20) NOT NULL,
 zh TEXT NOT NULL,
 en TEXT NOT NULL,
 link VARCHAR(255) NOT NULL,
 PRIMARY KEY(game,game_clock,kind),
 FOREIGN KEY(player_id,game) REFERENCES PlayerGameStats(PlayerGameStats_PlayerID,PlayerGameStats_GameID),
 CHECK (player_id=22)
) CHARACTER SET utf8mb4;

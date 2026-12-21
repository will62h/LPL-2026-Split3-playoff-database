CREATE TABLE P1Champion (
  champion_id CHAR(64) PRIMARY KEY,
  champion_name VARCHAR(100) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE P1Source (
  game_id INT UNSIGNED PRIMARY KEY,
  source_id VARCHAR(180) NOT NULL UNIQUE,
  match_url VARCHAR(512) NOT NULL,
  snapshot_path VARCHAR(255) NOT NULL,
  snapshot_sha256 CHAR(64) NOT NULL,
  patch_label VARCHAR(24) NOT NULL,
  FOREIGN KEY (game_id) REFERENCES Game(Game_ID)
) ENGINE=InnoDB;

CREATE TABLE P1Team (
  game_id INT UNSIGNED NOT NULL,
  team_id INT UNSIGNED NOT NULL,
  selection_slot CHAR(1) NOT NULL CHECK (selection_slot IN ('F','S')),
  source_side TINYINT NOT NULL CHECK (source_side IN (1,2)),
  map_color VARCHAR(4) NULL CHECK (map_color IN ('blue','red')),
  team_gold INT UNSIGNED NOT NULL,
  team_damage INT UNSIGNED NOT NULL,
  team_kills INT UNSIGNED NOT NULL,
  PRIMARY KEY (game_id,team_id),
  UNIQUE (game_id,selection_slot),
  UNIQUE (game_id,source_side),
  UNIQUE (game_id,map_color),
  FOREIGN KEY (game_id) REFERENCES P1Source(game_id),
  FOREIGN KEY (team_id) REFERENCES Team(Team_ID)
) ENGINE=InnoDB;

CREATE TABLE P1Player (
  game_id INT UNSIGNED NOT NULL,
  player_id INT UNSIGNED NOT NULL,
  team_id INT UNSIGNED NOT NULL,
  source_role VARCHAR(12) NOT NULL,
  gold_earned INT UNSIGNED NOT NULL,
  damage INT UNSIGNED NOT NULL,
  kp_pct DECIMAL(9,6) NULL CHECK (kp_pct BETWEEN 0 AND 100),
  PRIMARY KEY (game_id,player_id),
  UNIQUE (game_id,team_id,player_id),
  UNIQUE (game_id,team_id,source_role),
  FOREIGN KEY (player_id,game_id) REFERENCES PlayerGameStats(PlayerGameStats_PlayerID,PlayerGameStats_GameID),
  FOREIGN KEY (game_id,team_id) REFERENCES P1Team(game_id,team_id)
) ENGINE=InnoDB;

CREATE TABLE P1Action (
  game_id INT UNSIGNED NOT NULL,
  team_id INT UNSIGNED NOT NULL,
  action_kind VARCHAR(4) NOT NULL,
  source_position TINYINT NOT NULL CHECK (source_position BETWEEN 1 AND 5),
  champion_id CHAR(64) NOT NULL,
  player_id INT UNSIGNED NULL,
  modeled_step TINYINT NOT NULL CHECK (modeled_step BETWEEN 1 AND 20),
  PRIMARY KEY (game_id,team_id,action_kind,source_position),
  UNIQUE (game_id,modeled_step),
  UNIQUE (game_id,champion_id),
  UNIQUE (game_id,player_id),
  CHECK ((action_kind='pick' AND player_id IS NOT NULL) OR
         (action_kind='ban' AND player_id IS NULL)),
  FOREIGN KEY (game_id,team_id) REFERENCES P1Team(game_id,team_id),
  FOREIGN KEY (game_id,team_id,player_id) REFERENCES P1Player(game_id,team_id,player_id),
  FOREIGN KEY (champion_id) REFERENCES P1Champion(champion_id)
) ENGINE=InnoDB;

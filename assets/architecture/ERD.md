# Current relational model

All twelve base tables are shown. Labels describe foreign keys. Source and evidence rows can be absent during ingestion. View definitions are in [base views](../../sql/04_create_views.sql) and [migrations](../../sql/migrations).

```mermaid
erDiagram
    Team ||--o{ Player : roster
    Team ||--o{ Series : team_one
    Team ||--o{ Series : team_two
    Team ||--o{ Series : series_winner
    Series ||--|{ Game : contains
    Team ||--o{ Game : game_winner
    Player ||--o{ PlayerGameStats : appears
    Game ||--|{ PlayerGameStats : records
    Game ||--o| P1Source : identifies
    P1Source ||--o{ P1Team : maps
    Team ||--o{ P1Team : participates
    PlayerGameStats ||--o| P1Player : enriches
    P1Team ||--o{ P1Player : fields
    P1Team ||--o{ P1Action : drafts
    P1Player o|--o{ P1Action : assigns
    P1Champion ||--o{ P1Action : references
    PlayerGameStats ||--o{ KnightCheckpoint : sampled
    PlayerGameStats ||--o{ KnightObservation : annotated
```

The appearance key is (player, game). Draft records use game, team, action type and source slot. Modeled step is separately unique per game. Ban records do not reference a player. Aggregate observations and checkpoints separately before joining. A direct many-to-many join would inflate player totals.

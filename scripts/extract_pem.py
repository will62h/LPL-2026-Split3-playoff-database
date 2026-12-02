"""PEM.LOL LPL 2026 Split 3 playoffs -> five database CSV tables.

Python 3.10+, standard library only. Run: py extract_pem.py
CSV blanks mean unknown/SQL NULL. IDs are local to this complete export.
"""
import argparse
import csv
import json
import re
import time
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent
PREFIX = "https://pem.lol/lpl/2026/split-3/matches/"
# Explicit reviewed allowlist: excludes group stage and Knight's Road.
SLUGS = (
    "top-esports-vs-lgd-gaming-2026-08-29",
    "jd-gaming-vs-team-we-2026-08-30",
    "bilibili-gaming-vs-team-we-2026-09-03",
    "anyone-s-legend-vs-lgd-gaming-2026-09-04",
    "invictus-gaming-vs-top-esports-2026-09-05",
    "ninjas-in-pyjamas-cn-vs-jd-gaming-2026-09-05",
    "invictus-gaming-vs-team-we-2026-09-06",
    "ninjas-in-pyjamas-cn-vs-lgd-gaming-2026-09-06",
    "anyone-s-legend-vs-bilibili-gaming-2026-09-07",
    "invictus-gaming-vs-lgd-gaming-2026-09-08",
    "anyone-s-legend-vs-invictus-gaming-2026-09-12",
    "bilibili-gaming-vs-anyone-s-legend-2026-09-13",
)
ROLES = {"Top": "TOP", "Jungle": "JUNGLE", "Mid": "MID", "Bot": "ADC", "Support": "SUPPORT"}
FIELDS = {
    "teams": ["Team_ID", "Team_Name", "Team_Abbreviation", "Team_FoundedYear", "Team_HeadquartersCity", "Team_IsActive"],
    "players": ["Player_ID", "Player_Name", "Player_Position", "Player_TeamID", "Player_BirthDate", "Player_Nationality", "Player_DebutYear"],
    "series": ["Series_ID", "Series_Date", "Series_Team1ID", "Series_Team2ID", "Series_WinnerTeamID", "Series_Status"],
    "games": ["Game_ID", "Game_SeriesID", "Game_Number", "Game_WinnerTeamID", "Game_Duration", "Game_Status"],
    "player_game_stats": ["PlayerGameStats_PlayerID", "PlayerGameStats_GameID", "PlayerGameStats_ChampionPlayed", "PlayerGameStats_Kills", "PlayerGameStats_Deaths", "PlayerGameStats_Assists", "PlayerGameStats_CS", "PlayerGameStats_DamageSharePct"],
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def write_csv(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.inside = False
        self.current = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.inside, self.current = True, []

    def handle_data(self, data):
        if self.inside:
            self.current.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self.inside:
            self.scripts.append("".join(self.current))
            self.inside = False


def walk(value):
    if isinstance(value, dict):
        if isinstance(value.get("games"), list) and "team1" in value and "slug" in value:
            yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def parse_match(html, slug):
    """Decode JSON strings in Next.js Flight; never execute page JavaScript."""
    parser = Scripts()
    parser.feed(html)
    chunks = []
    decoder = json.JSONDecoder()
    for script in parser.scripts:
        for marker in re.finditer(r"self\.__next_f\.push\(", script):
            try:
                data, _ = decoder.raw_decode(script[marker.end():].lstrip())
            except json.JSONDecodeError:
                continue
            if isinstance(data, list) and len(data) > 1 and data[0] == 1 and isinstance(data[1], str):
                chunks.append(data[1])
    matches = []
    for line in "".join(chunks).splitlines():
        _, sep, payload = line.partition(":")
        if not sep:
            continue
        try:
            value = json.loads(payload)
        except json.JSONDecodeError:
            continue
        matches.extend(x for x in walk(value) if x["slug"] == slug)
    require(bool(matches), f"{slug}: match JSON not found; PEM page format may have changed")
    require(all(x == matches[0] for x in matches), f"{slug}: conflicting payloads")
    return matches[0]


def load_html(url, cache, offline=False, refresh=False):
    slug = urlparse(url).path.rsplit("/", 1)[-1]
    path = cache / (slug + ".html")
    if path.exists() and not refresh:
        return path.read_text(encoding="utf-8-sig")
    require(not offline, f"Missing cached page: {path}")
    last = None
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=45) as response:
                html = response.read().decode("utf-8")
            # Cache only pages containing the expected match payload.
            parse_match(html, slug)
            path.write_text(html, encoding="utf-8")
            time.sleep(1)
            return html
        except Exception as exc:
            last = exc
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Failed after 3 attempts: {url}: {last}")


def export(matches, out):
    tables = {name: [] for name in FIELDS}
    team_data = {}
    player_data = {}
    for m in matches:
        for t in (m["team1"], m["team2"]):
            key = t.get("page") or t["name"]
            require(key not in team_data or team_data[key] == (t["name"], t["short"]), "Inconsistent team identity")
            team_data[key] = (t["name"], t["short"])
    require(len(team_data) == 8, "Expected eight playoff teams")
    require(len({v[1] for v in team_data.values()}) == 8, "Duplicate team abbreviations")
    tids = {key: i for i, key in enumerate(sorted(team_data), 1)}
    for key, tid in tids.items():
        name, short = team_data[key]
        # Participation establishes active status at this competition's reference date.
        tables["teams"].append(dict(zip(FIELDS["teams"], [tid, name, short, None, None, 1])))

    def team_id(t):
        return tids[t.get("page") or t["name"]]

    for m in matches:
        for g in m["games"]:
            for t in g["teams"]:
                for p in t["players"]:
                    key = p.get("player_page") or p["name"]
                    identity = (p["name"], ROLES[p["role"]], team_id(t["team"]))
                    require(key not in player_data or player_data[key] == identity, f"Roster/role change: {key}; review fixed-roster schema")
                    player_data[key] = identity
    pids = {key: i for i, key in enumerate(sorted(player_data), 1)}
    for key, pid in pids.items():
        name, role, tid = player_data[key]
        tables["players"].append(dict(zip(FIELDS["players"], [pid, name, role, tid, None, None, None])))
    provenance = []
    seen_source_games = set()
    for sid, m in enumerate(sorted(matches, key=lambda x: (x["scheduled_at"], x["slug"])), 1):
        t1, t2 = team_id(m["team1"]), team_id(m["team2"])
        require(t1 != t2 and m["best_of"] == 5, f"Invalid series: {m['slug']}")
        require(m["winner"] in (1, 2), "Missing series winner")
        winner = {1: t1, 2: t2}[m["winner"]]
        games = sorted(m["games"], key=lambda x: x["n"])
        scores = {t1: m["team1_score"], t2: m["team2_score"]}
        require(max(scores.values()) == 3 and min(scores.values()) in (0, 1, 2), "Invalid BO5 score")
        require(scores[winner] == 3, "Series winner disagrees with score")
        require(len(games) == sum(scores.values()), "Score/game count mismatch")
        require([g["n"] for g in games] == list(range(1, len(games)+1)), "Nonconsecutive game numbers")
        tables["series"].append(dict(zip(FIELDS["series"], [sid, m["scheduled_at"][:10], t1, t2, winner, "Completed"])))
        wins = Counter()
        for g in games:
            require(g["game_id"] not in seen_source_games, "Duplicate source game")
            seen_source_games.add(g["game_id"])
            require(len(g["teams"]) == 2 and {team_id(t["team"]) for t in g["teams"]} == {t1, t2}, "Wrong game participants")
            winners = [t for t in g["teams"] if t.get("is_winner") is True]
            require(len(winners) == 1, "Missing/ambiguous game winner")
            gwinner = team_id(winners[0]["team"])
            require(winners[0]["side"] == g["winner"], "Game side/winner mismatch")
            require(max(wins.values(), default=0) < 3, "Game after BO5 already decided")
            wins[gwinner] += 1
            require(type(g["duration_seconds"]) is int and g["duration_seconds"] > 0, "Missing duration")
            gid = len(tables["games"]) + 1
            tables["games"].append(dict(zip(FIELDS["games"], [gid, sid, g["n"], gwinner, g["duration_seconds"], "Completed"])))
            seen_players = set()
            for t in g["teams"]:
                ps = t["players"]
                require(len(ps) == 5, "Expected five players per team")
                require({p["role"] for p in ps} == set(ROLES), "Missing/duplicate game roles")
                damage = [p.get("damage") for p in ps]
                total = sum(damage) if all(type(d) is int and d >= 0 for d in damage) else None
                for p in ps:
                    pid = pids[p.get("player_page") or p["name"]]
                    require(pid not in seen_players, "Duplicate player in game")
                    seen_players.add(pid)
                    require(bool(p.get("champion")), "Missing champion")
                    for stat in ("kills", "deaths", "assists", "cs"):
                        require(type(p.get(stat)) is int and p[stat] >= 0, f"Missing/invalid {stat}")
                    share = None if not total else str((Decimal(p["damage"]) * 100 / Decimal(total)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                    values = [pid, gid, p["champion"], p["kills"], p["deaths"], p["assists"], p["cs"], share]
                    tables["player_game_stats"].append(dict(zip(FIELDS["player_game_stats"], values)))
            require(len(seen_players) == 10, "Expected ten distinct players")
            provenance.append({"Series_ID": sid, "Game_ID": gid, "match_url": PREFIX+m["slug"], "source_game_id": g["game_id"], "source_stage": m["stage"], "source_datetime": g["played_at"], "patch": g.get("patch")})
        require(dict(wins) == {k: v for k, v in scores.items() if v}, "Game winners disagree with series score")
    counts = {name: len(rows) for name, rows in tables.items()}
    require(counts["series"] == 12 and counts["games"] == 49 and counts["player_game_stats"] == 490, f"Unexpected coverage: {counts}")
    # Write final tables only after every match passes validation.
    for name, rows in tables.items():
        write_csv(out / (name + ".csv"), FIELDS[name], rows)
    write_csv(out / "source_map.csv", list(provenance[0]), provenance)
    report = {"scope": "LPL 2026 Split 3 playoffs main bracket; excludes Knight's Road", "counts": counts,
              "validated": True, "date_policy": "Date as supplied by PEM scheduled_at; source has no timezone offset",
              "null_policy": "Blank CSV fields are unknown/SQL NULL, never zero",
              "id_policy": "Deterministic local export IDs; import all tables together into empty staging tables",
              "unavailable_fields": ["Team_FoundedYear", "Team_HeadquartersCity", "Player_BirthDate", "Player_Nationality", "Player_DebutYear"]}
    (out / "validation_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=BASE / "playoff_match_urls.csv")
    parser.add_argument("--out", type=Path, default=BASE.parent / "data/raw")
    parser.add_argument("--offline", action="store_true", help="Use included structured JSON snapshots only")
    parser.add_argument("--refresh", action="store_true", help="Download fresh HTML")
    args = parser.parse_args()
    require(not (args.offline and args.refresh), "--offline and --refresh cannot be combined")
    args.out.mkdir(parents=True, exist_ok=True)
    cache = BASE / "cache"
    cache.mkdir(exist_ok=True)
    with args.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    require(len(rows) == len({r["match_slug"] for r in rows}), "Duplicate input slugs")
    selected = {r["match_slug"]: r for r in rows if r["match_slug"] in SLUGS}
    require(set(selected) == set(SLUGS), "Input is missing one or more of the 12 reviewed playoff series")
    matches = []
    for slug in SLUGS:
        url = selected[slug]["match_url"]
        require(url == PREFIX + slug, f"Unexpected URL: {url}")
        print("Reading:", slug, flush=True)
        if args.offline:
            m = json.loads((cache / (slug + ".json")).read_text(encoding="utf-8"))
            require(m["slug"] == slug, "Snapshot slug does not match reviewed URL")
        else:
            m = parse_match(load_html(url, cache, args.offline, args.refresh), slug)
            require(m["edition"]["league"] == "lpl" and m["edition"]["year"] == 2026 and m["edition"]["slug"] == "split-3", "Wrong tournament")
        require("Grand Finals" in m["stage"], f"Unexpected playoff stage: {m['stage']}")
        matches.append(m)
        # Retain only relevant match data, not all-time/H2H statistics.
        compact = {k: m[k] for k in ("slug", "stage", "scheduled_at", "team1", "team2", "team1_score", "team2_score", "winner", "best_of", "games")}
        (cache / (slug + ".json")).write_text(json.dumps(compact, ensure_ascii=False, indent=2), encoding="utf-8")
    write_csv(args.out / "playoff_match_urls.csv", ["match_slug", "match_url"], [{"match_slug": s, "match_url": PREFIX+s} for s in SLUGS])
    export(matches, args.out)


if __name__ == "__main__":
    main()

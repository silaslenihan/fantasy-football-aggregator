# league_history_stats.py

import os
from collections import defaultdict
from yfpy.query import YahooFantasySportsQuery
from dotenv import load_dotenv
load_dotenv()

CONSUMER_KEY = os.environ.get("YAHOO_CONSUMER_KEY", "YOUR_CONSUMER_KEY")
CONSUMER_SECRET = os.environ.get("YAHOO_CONSUMER_SECRET", "YOUR_CONSUMER_SECRET")
TARGET_LEAGUE_NAME = os.environ.get("YAHOO_LEAGUE_NAME", "YOUR_LEAGUE_NAME")
TARGET_LEAGUE_ID = os.environ.get("YAHOO_LEAGUE_ID", "YOUR_LEAGUE_ID")

GAME_CODE = "nfl"          
CURRENT_SEASON = 2025
LATEST_WEEK = 11
SEASONS = [2016,2018,2023,2024,2025] # put in whatever seasons

def setup_query():
    print(CONSUMER_KEY, CONSUMER_SECRET)
    return YahooFantasySportsQuery(
        game_code=GAME_CODE,
        yahoo_consumer_key=CONSUMER_KEY,
        yahoo_consumer_secret=CONSUMER_SECRET,
        league_id=TARGET_LEAGUE_ID,
    )

def find_league_keys(query, seasons):
    keys = {}

    for season in seasons:
        print(f"\n=== Fetching league for season {season} ===")
        game_key = query.get_game_key_by_season(season)
        leagues = query.get_user_leagues_by_game_key(game_key)

        for lg in leagues:
            league_name = lg.name.decode() if isinstance(lg.name, bytes) else lg.name   

            if league_name == TARGET_LEAGUE_NAME or (TARGET_LEAGUE_ID and lg.league_id == TARGET_LEAGUE_ID):
                keys[season] = lg.league_key
                print(f"Found league {lg.league_key} for season {season}")
                break

        if season not in keys:
            print(f"⚠️ No matching league found for season {season}")

    return keys

def get_weekly_team_points(query, season):
    season_weeks = []

    meta = query.get_league_metadata()
    start_week = int(meta.start_week)
    end_week = int(meta.end_week)
    regular_season_end = end_week -3 

    # hardcode endweek bc lazy
    if season == CURRENT_SEASON: 
        end_week = LATEST_WEEK
        regular_season_end = LATEST_WEEK

    print(f"League runs weeks {start_week} → {end_week}")

    teams = query.get_league_teams()
    team_lookup = {}

    for t in teams:
        name = t.name.decode() if isinstance(t.name, bytes) else t.name
        manager = t.managers[0].nickname.decode() if isinstance(t.managers[0].nickname, bytes) else t.managers[0].nickname
        full_name = f"{name} ({manager}) ({season})"
        team_lookup[t.team_key] = full_name

    for week in range(start_week, end_week + 1):
        print(f"  Pulling week {week}...")

        matchups = query.get_league_matchups_by_week(week)

        for matchup in matchups:
            for team in matchup.teams:
                season_weeks.append({
                    "team_key": team.team_key,
                    "team_name": team_lookup[team.team_key],
                    "week": week,
                    "points": float(team.points),
                    "regular_season_end": regular_season_end,
                })

    return season_weeks


def compute_stats(all_weeks):
    team_regular = defaultdict(list)
    team_all = defaultdict(list)
    team_this_year = defaultdict(list)

    highest = {"team": None, "points": -999}
    lowest = {"team": None, "points": 999}

    for entry in all_weeks:
        team = entry["team_name"]
        week = entry["week"]
        pts = entry["points"]
        season = entry["season"]

        # dont include current season in all bc its now (lazy ik)
        if season < CURRENT_SEASON:
            team_all[team].append(pts)
        else:
            team_this_year[team].append(pts)

        if week <= entry["regular_season_end"]:
            team_regular[team].append(pts)

        if pts > highest["points"]:
            highest = {"team": team + f" ({week})", "points": pts}
        if pts < lowest["points"]:
            lowest = {"team": team + f" ({week})", "points": pts}

    avg_regular = {team: sum(pts) / len(pts) for team, pts in team_regular.items()}
    avg_all = {team: sum(pts) / len(pts) for team, pts in team_all.items()}
    avg_this_year = {team: sum(pts) / len(pts) for team, pts in team_this_year.items()}

    best_regular = max(avg_regular.items(), key=lambda x: x[1])
    worst_regular = min(avg_regular.items(), key=lambda x: x[1])

    best_all = max(avg_all.items(), key=lambda x: x[1])
    worst_all = min(avg_all.items(), key=lambda x: x[1])
    
    worst_this_year = min(avg_this_year.items(), key=lambda x: x[1])

    return {
        "best_regular": best_regular,
        "worst_regular": worst_regular,
        "best_all": best_all,
        "worst_all": worst_all,
        "highest": highest,
        "lowest": lowest,
        "worst_this_year": worst_this_year,
    }

def main():
    query = setup_query()

    league_keys = find_league_keys(query, SEASONS)

    all_weeks = []

    for season, league_key in league_keys.items():
        print(f"\n=== Pulling weekly scores for {season} ===")
        query.game_id = league_key.split(".")[0]
        query.league_id = league_key.split(".")[2]
        season_weeks = get_weekly_team_points(query, season)
        for entry in season_weeks:
            entry["season"] = season
        all_weeks.extend(season_weeks)

    print("\n=== Computing statistics... ===")
    stats = compute_stats(all_weeks)

    print("\n\n==================== RESULTS ====================")

    print(f"Most average points per week (regular season): {stats['best_regular'][0]} — {stats['best_regular'][1]:.2f}")
    print(f"Least average points per week (regular season): {stats['worst_regular'][0]} — {stats['worst_regular'][1]:.2f}")

    print(f"\nMost average points per week (including playoffs pre {CURRENT_SEASON}): {stats['best_all'][0]} — {stats['best_all'][1]:.2f}")

    print(f"\nHighest single week total: {stats['highest']['team']} — {stats['highest']['points']:.2f}")
    print(f"Lowest single week total: {stats['lowest']['team']} — {stats['lowest']['points']:.2f}")

    print(f"\nLeast average points per week ({CURRENT_SEASON} only): {stats['worst_this_year'][0]} — {stats['worst_this_year'][1]:.2f}")

    print("=================================================")


if __name__ == "__main__":
    main()

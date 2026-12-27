from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
import json
import math
import os
import threading
import time

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BASE_DIR = Path(__file__).resolve().parent
SAMPLE_PLAYERS = json.loads((BASE_DIR / "data/players.json").read_text())
SAMPLE_TEAMS = json.loads((BASE_DIR / "data/teams.json").read_text())

app = FastAPI(
    title="CourtVision NBA Analytics API",
    version="1.1.0",
    description="NBA player analytics, comparisons, and matchup estimates using NBA Stats data when available.",
)
origins = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

CACHE_SECONDS = 15 * 60
_cache = {}
_cache_lock = threading.Lock()


class PredictionRequest(BaseModel):
    home_team: str = Field(min_length=3, max_length=3)
    away_team: str = Field(min_length=3, max_length=3)
    home_court: bool = True


def current_nba_season() -> str:
    today = date.today()
    start_year = today.year if today.month >= 10 else today.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def _cached_fetch(key, fetcher):
    now = time.time()
    with _cache_lock:
        cached = _cache.get(key)
        if cached and now - cached["time"] < CACHE_SECONDS:
            return cached["value"]

    # Network calls happen outside the lock so different requests do not block each other.
    value = fetcher()
    with _cache_lock:
        _cache[key] = {"time": time.time(), "value": value}
    return value


def _fetch_live_players():
    season = current_nba_season()
    try:
        from nba_api.stats.endpoints import leaguedashplayerstats

        frame = leaguedashplayerstats.LeagueDashPlayerStats(
            season=season,
            season_type_all_star="Regular Season",
            per_mode_detailed="PerGame",
            measure_type_detailed_defense="Base",
            timeout=35,
        ).get_data_frames()[0]

        if frame.empty:
            raise RuntimeError(f"NBA Stats returned no player rows for {season}.")

        rows = []
        for item in frame.to_dict(orient="records"):
            rows.append({
                "id": int(item["PLAYER_ID"]),
                "name": str(item["PLAYER_NAME"]),
                "team": str(item.get("TEAM_ABBREVIATION") or "FA"),
                "position": "—",
                "age": round(float(item.get("AGE") or 0)),
                "ppg": round(float(item.get("PTS") or 0), 1),
                "rpg": round(float(item.get("REB") or 0), 1),
                "apg": round(float(item.get("AST") or 0), 1),
                "spg": round(float(item.get("STL") or 0), 1),
                "bpg": round(float(item.get("BLK") or 0), 1),
                "fg_pct": round(float(item.get("FG_PCT") or 0), 3),
                "three_pct": round(float(item.get("FG3_PCT") or 0), 3),
                "games": int(item.get("GP") or 0),
            })
        return {
            "items": rows,
            "source": "NBA.com Stats via nba_api",
            "season": season,
            "fallback": False,
            "warning": None,
        }
        except Exception as exc:
        print(f"NBA PLAYER API ERROR: {type(exc).__name__}: {exc}")

        return {
            "items": SAMPLE_PLAYERS,
            "source": "Bundled sample dataset (NBA Stats request unavailable)",
            "season": season,
            "fallback": True,
            "warning": f"Could not retrieve live player stats: {type(exc).__name__}: {exc}",
        }


def _fetch_live_teams():
    season = current_nba_season()
    try:
        from nba_api.stats.endpoints import leaguedashteamstats

        frame = leaguedashteamstats.LeagueDashTeamStats(
            season=season,
            season_type_all_star="Regular Season",
            per_mode_detailed="PerGame",
            measure_type_detailed_defense="Base",
            timeout=35,
        ).get_data_frames()[0]
        if frame.empty:
            raise RuntimeError(f"NBA Stats returned no team rows for {season}.")

        rows = []
        for item in frame.to_dict(orient="records"):
            win_pct = float(item.get("W_PCT") or 0)
            plus_minus = float(item.get("PLUS_MINUS") or 0)
            # A transparent Elo-like proxy derived from current-season results,
            # not an official NBA rating.
            rating = 1000 + (win_pct - 0.5) * 400 + plus_minus * 2
            rows.append({
                "code": str(item["TEAM_ABBREVIATION"]),
                "name": str(item["TEAM_NAME"]),
                "rating": round(rating, 1),
                "wins": int(item.get("W") or 0),
                "losses": int(item.get("L") or 0),
                "win_pct": round(win_pct, 3),
                "plus_minus": round(plus_minus, 1),
            })
        return {
            "items": rows,
            "source": "NBA.com Stats via nba_api",
            "season": season,
            "fallback": False,
            "warning": None,
        }
        except Exception as exc:
        print(f"NBA TEAM API ERROR: {type(exc).__name__}: {exc}")

        return {
            "items": SAMPLE_TEAMS,
            "source": "Bundled sample dataset (NBA Stats request unavailable)",
            "season": season,
            "fallback": True,
            "warning": f"Could not retrieve live team stats: {type(exc).__name__}: {exc}",
        }


def player_dataset():
    return _cached_fetch(("players", current_nba_season()), _fetch_live_players)


def team_dataset():
    return _cached_fetch(("teams", current_nba_season()), _fetch_live_teams)


@app.get("/api/health")
def health():
    data = player_dataset()
    return {
        "status": "ok",
        "service": "CourtVision",
        "season": data["season"],
        "player_source": data["source"],
        "using_sample_fallback": data["fallback"],
        "players": len(data["items"]),
    }


@app.get("/api/players")
def get_players(search: str = "", sort_by: str = "ppg", limit: int = Query(500, ge=1, le=500)):
    allowed = {"ppg", "rpg", "apg", "spg", "bpg", "fg_pct", "three_pct", "name"}
    if sort_by not in allowed:
        raise HTTPException(400, f"sort_by must be one of: {', '.join(sorted(allowed))}")
    data = player_dataset()
    result = [p for p in data["items"] if search.lower() in p["name"].lower() or search.lower() in p["team"].lower()]
    result.sort(key=lambda p: p[sort_by], reverse=(sort_by != "name"))
    return {
        "items": result[:limit],
        "total": len(result),
        "source": data["source"],
        "season": data["season"],
        "fallback": data["fallback"],
        "warning": data["warning"],
    }


@app.get("/api/players/compare")
def compare_players(first: int, second: int):
    if first == second:
        raise HTTPException(400, "Choose two different players.")
    by_id = {p["id"]: p for p in player_dataset()["items"]}
    if first not in by_id or second not in by_id:
        raise HTTPException(404, "One or both player IDs were not found. Refresh the player list and try again.")
    return {
        "players": [by_id[first], by_id[second]],
        "metrics": ["ppg", "rpg", "apg", "spg", "bpg", "fg_pct", "three_pct"],
    }


@app.get("/api/teams")
def get_teams():
    data = team_dataset()
    return {
        "items": data["items"],
        "source": data["source"],
        "season": data["season"],
        "fallback": data["fallback"],
        "warning": data["warning"],
    }


@app.post("/api/predict")
def predict_game(request: PredictionRequest):
    data = team_dataset()
    team_by_code = {team["code"]: team for team in data["items"]}
    home = team_by_code.get(request.home_team.upper())
    away = team_by_code.get(request.away_team.upper())
    if not home or not away:
        raise HTTPException(404, "Unknown team code. Refresh teams and try again.")
    if home["code"] == away["code"]:
        raise HTTPException(400, "Home and away teams must be different.")

    # Elo-style logistic estimate based on current-season win percentage and point differential.
    difference = home["rating"] + (65 if request.home_court else 0) - away["rating"]
    home_probability = 1 / (1 + 10 ** (-difference / 400))
    method = "Current-season team performance proxy" if not data["fallback"] else "Sample Elo-style baseline"
    disclaimer = (
        "Educational estimate based on current-season team results and point differential; not a trained model or betting advice."
        if not data["fallback"] else
        "Educational estimate using illustrative sample ratings; not a trained model or betting advice."
    )
    return {
        "home": home,
        "away": away,
        "home_win_probability": round(home_probability * 100, 1),
        "away_win_probability": round((1 - home_probability) * 100, 1),
        "predicted_winner": home["name"] if home_probability >= 0.5 else away["name"],
        "rating_difference": round(difference, 1),
        "method": method,
        "disclaimer": disclaimer,
        "source": data["source"],
        "season": data["season"],
        "fallback": data["fallback"],
    }


@app.get("/api/games/live")
async def live_games(game_date: str = ""):
    """Fetch the ESPN public scoreboard. If unavailable, return a clear source error, not fabricated games."""
    selected_date = game_date or date.today().strftime("%Y%m%d")
    if len(selected_date) == 10 and "-" in selected_date:
        selected_date = selected_date.replace("-", "")
    if not (len(selected_date) == 8 and selected_date.isdigit()):
        raise HTTPException(400, "Date must be YYYY-MM-DD or YYYYMMDD.")
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={selected_date}"
    try:
        async with httpx.AsyncClient(timeout=8.0, headers={"User-Agent": "CourtVision/1.1"}) as client:
            response = await client.get(url)
            response.raise_for_status()
            payload = response.json()
        events = []
        for event in payload.get("events", []):
            competition = (event.get("competitions") or [{}])[0]
            competitors = competition.get("competitors", [])
            home = next((c for c in competitors if c.get("homeAway") == "home"), {})
            away = next((c for c in competitors if c.get("homeAway") == "away"), {})
            status = event.get("status", {}).get("type", {})
            events.append({
                "id": event.get("id"), "name": event.get("name"), "date": event.get("date"),
                "status": status.get("detail", "Scheduled"), "completed": status.get("completed", False),
                "home": {"name": home.get("team", {}).get("displayName", "Home"), "abbreviation": home.get("team", {}).get("abbreviation", ""), "score": home.get("score")},
                "away": {"name": away.get("team", {}).get("displayName", "Away"), "abbreviation": away.get("team", {}).get("abbreviation", ""), "score": away.get("score")},
            })
        return {"items": events, "date": selected_date, "source": "ESPN public scoreboard"}
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(503, f"Live scoreboard is temporarily unavailable: {exc.__class__.__name__}. Try again later.")

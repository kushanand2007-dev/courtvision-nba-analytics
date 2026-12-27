from datetime import date
from functools import lru_cache
import os
import time

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

BALLDONTLIE_BASE = "https://api.balldontlie.io/v1"
API_TIMEOUT = 20.0
CACHE_SECONDS = 30 * 60

app = FastAPI(
    title="CourtVision NBA Analytics API",
    version="2.0.0",
    description=(
        "CourtVision uses the BALLDONTLIE free NBA API for player profiles, "
        "teams, and game schedules. Player and team statistical endpoints "
        "are not included in the free plan."
    ),
)

origins = [item.strip() for item in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if item.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class PredictionRequest(BaseModel):
    home_team: str = Field(min_length=3, max_length=3)
    away_team: str = Field(min_length=3, max_length=3)
    home_court: bool = True


def _api_key() -> str:
    key = os.getenv("BALLDONTLIE_API_KEY", "").strip()
    if not key:
        raise HTTPException(
            status_code=503,
            detail="BALLDONTLIE_API_KEY is missing. Add it to the Render environment variables.",
        )
    return key


def _bdl_get(endpoint: str, params=None):
    url = f"{BALLDONTLIE_BASE}/{endpoint.lstrip('/')}"
    try:
        response = httpx.get(
            url,
            headers={"Authorization": _api_key(), "Accept": "application/json"},
            params=params,
            timeout=API_TIMEOUT,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"BALLDONTLIE connection failed: {type(exc).__name__}.") from exc

    if response.status_code == 401:
        raise HTTPException(
            status_code=502,
            detail="BALLDONTLIE rejected the API key or the requested endpoint is not included in your plan.",
        )
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="BALLDONTLIE free-plan limit reached (5 requests per minute). Wait a minute and try again.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail=f"BALLDONTLIE returned HTTP {response.status_code}.")

    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="BALLDONTLIE returned an invalid JSON response.") from exc


def _cache_for(seconds: int, function):
    """Small time-based cache to respect the free plan's 5-requests/minute limit."""
    cached = getattr(function, "_cache", None)
    now = time.time()
    if cached and now - cached[0] < seconds:
        return cached[1]
    value = function()
    function._cache = (now, value)
    return value


def _fetch_players():
    # One maximum-size page keeps the initial dashboard load within the free API limit.
    payload = _bdl_get("players", {"per_page": 100})
    rows = []
    for item in payload.get("data", []):
        team = item.get("team") or {}
        first = item.get("first_name") or ""
        last = item.get("last_name") or ""
        rows.append({
            "id": int(item["id"]),
            "name": f"{first} {last}".strip(),
            "team": team.get("abbreviation") or "—",
            "team_name": team.get("full_name") or "Free agent / not assigned",
            "position": item.get("position") or "—",
            "height": item.get("height") or "—",
            "weight": item.get("weight") or "—",
            "jersey_number": item.get("jersey_number") or "—",
            "college": item.get("college") or "—",
            "country": item.get("country") or "—",
            "draft_year": item.get("draft_year"),
            # The free BALLDONTLIE plan does not include player box-score or season stats.
            "ppg": None,
            "rpg": None,
            "apg": None,
            "spg": None,
            "bpg": None,
            "fg_pct": None,
            "three_pct": None,
            "games": None,
        })
    return {
        "items": rows,
        "source": "BALLDONTLIE NBA API (free player directory)",
        "season": current_nba_season(),
        "fallback": False,
        "stats_available": False,
        "warning": "Player statistical endpoints require a paid BALLDONTLIE plan. This list contains profile information only.",
        "next_cursor": (payload.get("meta") or {}).get("next_cursor"),
    }


def _fetch_teams():
    payload = _bdl_get("teams")
    rows = []
    for item in payload.get("data", []):
        rows.append({
            "id": item.get("id"),
            "code": item.get("abbreviation") or "—",
            "name": item.get("full_name") or item.get("name") or "Unknown team",
            "city": item.get("city") or "—",
            "conference": item.get("conference") or "—",
            "division": item.get("division") or "—",
            # Standings/team season averages are not part of the free plan.
            "rating": None,
            "wins": None,
            "losses": None,
            "win_pct": None,
            "plus_minus": None,
        })
    return {
        "items": rows,
        "source": "BALLDONTLIE NBA API (teams directory)",
        "season": current_nba_season(),
        "fallback": False,
        "stats_available": False,
        "warning": "Team standings and season averages are not included in the free plan.",
    }


def current_nba_season() -> str:
    today = date.today()
    start_year = today.year if today.month >= 10 else today.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def player_dataset():
    return _cache_for(CACHE_SECONDS, _fetch_players)


def team_dataset():
    return _cache_for(CACHE_SECONDS, _fetch_teams)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "service": "CourtVision",
        "provider": "BALLDONTLIE",
        "api_key_configured": bool(os.getenv("BALLDONTLIE_API_KEY", "").strip()),
        "free_plan_mode": True,
        "player_stats_available": False,
        "team_standings_available": False,
    }


@app.get("/api/players")
def get_players(search: str = "", limit: int = Query(100, ge=1, le=100)):
    data = player_dataset()
    needle = search.strip().casefold()
    result = [
        player for player in data["items"]
        if not needle or needle in player["name"].casefold()
        or needle in player["team"].casefold()
        or needle in player["team_name"].casefold()
    ]
    result.sort(key=lambda player: player["name"].casefold())
    return {
        "items": result[:limit],
        "total": len(result),
        "source": data["source"],
        "season": data["season"],
        "fallback": False,
        "stats_available": False,
        "warning": data["warning"],
        "directory_page_size": len(data["items"]),
        "next_cursor": data["next_cursor"],
    }


@app.get("/api/players/compare")
def compare_players(first: int, second: int):
    if first == second:
        raise HTTPException(400, "Choose two different players.")
    by_id = {player["id"]: player for player in player_dataset()["items"]}
    if first not in by_id or second not in by_id:
        raise HTTPException(404, "One or both player IDs were not found in the currently loaded directory page.")
    return {
        "players": [by_id[first], by_id[second]],
        "metrics": ["position", "height", "weight", "college", "country", "draft_year"],
        "source": "BALLDONTLIE NBA API (player profiles)",
        "stats_available": False,
    }


@app.get("/api/teams")
def get_teams():
    return team_dataset()


@app.post("/api/predict")
def predict_game(request: PredictionRequest):
    raise HTTPException(
        status_code=501,
        detail=(
            "Win-probability predictions require team standings or team statistics, "
            "which are not included in the BALLDONTLIE free plan. The free plan can still show teams and schedules."
        ),
    )


@app.get("/api/games/live")
def live_games(game_date: str = ""):
    selected_date = game_date or date.today().isoformat()
    if len(selected_date) == 8 and selected_date.isdigit():
        selected_date = f"{selected_date[:4]}-{selected_date[4:6]}-{selected_date[6:8]}"
    try:
        date.fromisoformat(selected_date)
    except ValueError as exc:
        raise HTTPException(400, "Date must be YYYY-MM-DD or YYYYMMDD.") from exc

    payload = _bdl_get("games", [("dates[]", selected_date), ("per_page", 100)])
    events = []
    for game in payload.get("data", []):
        home = game.get("home_team") or {}
        away = game.get("visitor_team") or {}
        status = game.get("status") or "Scheduled"
        state = game.get("status_state") or "unknown"
        events.append({
            "id": game.get("id"),
            "name": f"{away.get('abbreviation', 'Away')} at {home.get('abbreviation', 'Home')}",
            "date": game.get("date"),
            "status": status,
            "status_state": state,
            "completed": state == "final",
            "home": {
                "name": home.get("full_name") or "Home",
                "abbreviation": home.get("abbreviation") or "",
                "score": game.get("home_team_score"),
            },
            "away": {
                "name": away.get("full_name") or "Away",
                "abbreviation": away.get("abbreviation") or "",
                "score": game.get("visitor_team_score"),
            },
        })
    return {"items": events, "date": selected_date, "source": "BALLDONTLIE NBA games endpoint"}

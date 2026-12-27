# CourtVision — NBA Analytics & Prediction Platform

A full-stack portfolio project built with **Python, FastAPI, React, and JavaScript**. It includes a player database, player comparisons, an Elo-style matchup baseline, visual analytics, and a live NBA scoreboard connection.

## Features

- **Analytics dashboard:** player/team counts, scoring leaders, and player spotlight.
- **Player explorer:** search players and teams; sort by points, rebounds, assists, FG%, and 3P%.
- **Player comparison:** compare two players across seven statistical categories.
- **Matchup predictor:** estimate win probability from team ratings with an optional home-court adjustment.
- **Live scoreboard:** fetches the selected day's NBA scoreboard from ESPN's public scoreboard endpoint. If ESPN is unavailable, the UI reports the error instead of inventing scores.
- **Responsive layout:** desktop and mobile-friendly dashboard.

## Important data note

The bundled player statistics and team ratings are **illustrative sample data**, not a current official NBA dataset. The live scoreboard is fetched from ESPN. The predictor is an explainable Elo-style baseline using the illustrative team ratings; it is not a trained machine-learning model and should not be used for betting. This distinction is intentional so the app never presents demo statistics as live verified statistics.

## Requirements

- Python 3.10+
- Node.js 18+
- npm

## Run locally

Open two terminals from the project root.

### 1. Start the API

```bash
cd backend
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install and run:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### 2. Start the React app

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## Configuration

The frontend defaults to `http://localhost:8000`. To use another API URL, create `frontend/.env`:

```env
VITE_API_URL=http://localhost:8000
```

Optional backend CORS configuration (`backend/.env.example`):

```env
CORS_ORIGINS=http://localhost:5173
```

Set the environment variable in your shell before starting Uvicorn if your frontend runs elsewhere.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Health check and dataset status |
| GET | `/api/players` | Search and sort players (`search`, `sort_by`, `limit`) |
| GET | `/api/players/compare?first=1&second=2` | Compare two player IDs |
| GET | `/api/teams` | List teams and illustrative ratings |
| POST | `/api/predict` | Predict a matchup (`home_team`, `away_team`, `home_court`) |
| GET | `/api/games/live` | Today's ESPN scoreboard (`game_date=YYYY-MM-DD` optional) |

Example prediction request:

```json
{
  "home_team": "BOS",
  "away_team": "OKC",
  "home_court": true
}
```

## Project structure

```text
nba-analytics-platform/
├── backend/
│   ├── app/
│   │   ├── data/
│   │   │   ├── players.json
│   │   │   └── teams.json
│   │   └── main.py
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── main.jsx
│   │   └── styles.css
│   ├── index.html
│   ├── package.json
│   └── vite.config.js
└── README.md
```

## Next improvements

1. Replace the sample player/team files with a licensed, documented NBA statistics provider.
2. Add player game logs and rolling averages.
3. Train and evaluate a model using historical game-level data, with a time-based train/test split and calibration metrics.
4. Add automated backend tests and frontend component tests.
5. Add user accounts, saved comparisons, and deployment.

## Portfolio description

**CourtVision — NBA Analytics & Prediction Platform** — Built a full-stack sports analytics dashboard using React, JavaScript, Python, and FastAPI. Implemented searchable player statistics, head-to-head comparisons, interactive Recharts visualizations, an ESPN scoreboard integration, and an explainable Elo-style matchup probability baseline. Designed REST endpoints with input validation, CORS configuration, and clear separation between illustrative sample data and live scoreboard data.

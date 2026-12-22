# EyeROV Equipment Tracker

A simple, clean full-stack web app to track underwater robotics equipment in real time.

Built for the EyeROV Full-Stack Developer take-home assignment.

## Features

- **Add, edit, delete, and list equipment** (`name`, `type`, `status`)
- **REST API** built with FastAPI + Pydantic validation + auto-generated docs at `/docs`
- **SQLite database** (`data/equipment.db`) with automatic table setup and sample ROV items on first run
- **Live updates via WebSockets** (`/ws/equipment`) — changing an item's status in one browser tab updates every other open tab immediately (no page refresh!)
- **Search & status filters** (`All`, `Available`, `In Use`, `Maintenance`, `Faulty`) plus live summary counts
- **Bonus — Simple login** using PBKDF2 password hashing and HMAC-signed session tokens
- **Bonus — Docker setup** with `Dockerfile` and `docker-compose.yml` (persistent SQLite volume)

## Quick Start (One Command)

### Option 1: Local Python (recommended for quick demo)

On Linux / macOS:
```bash
./run_demo.sh
```

On Windows:
```bat
run_demo.bat
```

The script creates a `.venv`, installs dependencies, seeds the database automatically, and starts the app at:
- **Web App:** `http://localhost:8000`
- **Interactive API Docs:** `http://localhost:8000/docs`

### Option 2: Docker (Bonus)

```bash
docker compose up --build
```
*(Or run `./run_demo.sh --docker`)*

Then open `http://localhost:8000`. Database files persist in `./data/equipment.db`.

## Demo Login Accounts

| Username | Password | Role |
| --- | --- | --- |
| `operator` | `eyerov123` | `operator` |
| `admin` | `admin123` | `admin` |

## Project Structure

```text
equipment-tracker/
├── backend/
│   ├── main.py          # FastAPI routes, WebSocket endpoint, static serving
│   ├── database.py      # SQLite schema, sample seed data, CRUD queries
│   ├── auth.py          # Password hashing & signed token auth
│   ├── schemas.py       # Request/response validation models
│   └── ws_manager.py    # WebSocket connection manager & broadcast helper
├── frontend/
│   ├── index.html       # Login screen, equipment table, add/edit/delete modals
│   ├── styles.css       # Clean responsive UI & live update flash animation
│   └── app.js           # REST API calls + WebSocket live sync client
├── data/                # Created automatically (stores equipment.db)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── run_demo.sh          # One-command launcher (Linux/macOS)
├── run_demo.bat         # One-command launcher (Windows)
├── DEMO_SCRIPT.md       # 2–3 minute video walkthrough script
└── README.md
```

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/login` | Sign in and get bearer token |
| `GET` | `/api/me` | Get current signed-in user |
| `GET` | `/api/equipment` | List items (supports `?status=` and `?search=`) |
| `GET` | `/api/equipment/{id}` | Get one item |
| `POST` | `/api/equipment` | Create new item (broadcasts WebSocket event) |
| `PUT` | `/api/equipment/{id}` | Edit item (broadcasts WebSocket event) |
| `PATCH` | `/api/equipment/{id}/status` | Quick status update (broadcasts WebSocket event) |
| `DELETE` | `/api/equipment/{id}` | Delete item (broadcasts WebSocket event) |
| `GET` | `/api/health` | Health check + active WebSocket tab count |
| `WS` | `/ws/equipment?token=...` | Live WebSocket stream |

## How Real-Time Sync Works

1. Every logged-in browser tab opens a WebSocket connection to `/ws/equipment?token=<token>`.
2. When any user adds, edits, changes status, or deletes an item through the REST API, the backend saves the change to SQLite first.
3. Immediately after saving, `ws_manager.broadcast(...)` sends a small JSON event (`created`, `updated`, `status_changed`, or `deleted`) to every connected tab.
4. Each open tab updates its table row, summary counts, and shows a brief highlight + toast notification without reloading the page.

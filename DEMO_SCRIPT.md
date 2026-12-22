# 2–3 Minute Demo Video Script

Target length: **2 min 15 sec – 2 min 45 sec** (EyeROV asks for 2–3 minutes).

## Before You Hit Record

1. Start the app with:
   ```bash
   ./run_demo.sh
   ```
   *(Or on Windows: `run_demo.bat`. Or with Docker: `docker compose up --build`.)*
2. Open **two browser windows side by side** on your screen, both at `http://localhost:8000`.
3. Keep one terminal tab or VS Code window ready briefly if you want to show the folder structure / Docker files.
4. Make sure microphone audio is clear and zoom browser slightly (110%) so text is easy to read.

---

## Recording Timeline & What to Say

### 0:00 – 0:20 | Intro & Problem Overview
- **On screen:** Login page (`http://localhost:8000`).
- **Say:**
  > "Hi! This is my Equipment Tracker built for the EyeROV Full-Stack Developer assignment. It lets operators add, edit, delete, and track underwater robotics equipment with a SQLite database, a FastAPI REST API, live WebSocket updates across open tabs, plus simple login and Docker support as the bonus features."

### 0:20 – 0:45 | Bonus: Simple Login & Side-by-Side Setup
- **Action:** Click **Use operator** on the left window and click **Sign In**. Then sign in on the right window too (`operator` / `eyerov123` or `admin` / `admin123`).
- **Point out:** The green **Live** WebSocket badge in the top bar of both windows, summary counts, and pre-seeded ROV equipment items.
- **Say:**
  > "First, I added simple login backed by PBKDF2 password hashing and signed session tokens. Once signed in, both browser tabs show the green 'Live' badge, meaning both are connected to the WebSocket stream."

### 0:45 – 1:25 | Star Moment: Live WebSocket Status Sync
- **Action:**
  1. In the **LEFT window**, change `EyeROV TUNA #01` status dropdown from **In Use** to **Maintenance**.
  2. Pause 1 second so the viewer clearly sees the **RIGHT window** flash, update to **Maintenance**, update the summary card count, and show the live toast notification!
  3. Change `4K Subsea Camera A` in the **RIGHT window** from **Available** to **In Use** — watch the **LEFT window** update instantly.
- **Say:**
  > "Here is the real-time WebSocket sync. When I change 'EyeROV TUNA #01' from In Use to Maintenance in the left tab, the server saves it to SQLite and immediately broadcasts the event to every open tab. You can see the right tab update instantly with a highlight, updated summary counts, and a notification — no refresh needed. It works both ways."

### 1:25 – 2:00 | Full CRUD (Add, Filter, Edit, Delete)
- **Action:**
  1. Click **+ Add Equipment** → Name: `Depth Sensor D100`, Type: `Sensor`, Status: `Available` → click **Save Equipment**. (Watch it appear in **both** windows!)
  2. Click the **Edit** button on `Depth Sensor D100` → change status to `In Use` → Save.
  3. Click the **Maintenance** filter tab and type `TUNA` in the search box, then go back to **All**.
  4. Click **Delete** on `Depth Sensor D100` → confirm **Delete**. (Watch it disappear from **both** windows!)
- **Say:**
  > "Full CRUD is supported end to end. Adding a new item saves it in SQLite and pushes it to both tabs immediately. Editing works the same way, and operators can quickly search by name or type or filter by status. Deleting removes the record from the database and syncs across tabs right away."

### 2:00 – 2:25 | API Docs & Database Persistence
- **Action:** Click **API Docs** in the top bar (opens `http://localhost:8000/docs`). Scroll briefly showing `/api/login`, `/api/equipment`, `PATCH /api/equipment/{id}/status`, etc.
- **Say:**
  > "Because the backend uses FastAPI, interactive REST API docs are auto-generated at `/docs`, covering authentication, full CRUD, status updates, and a health check. Everything is stored in a persistent SQLite database."

### 2:25 – 2:45 | Bonus: Docker & Wrap-Up
- **Action:** Briefly switch to terminal showing `Dockerfile`, `docker-compose.yml`, and `run_demo.sh` (or `docker compose up --build`).
- **Say:**
  > "Finally, for the Docker bonus, I included a `Dockerfile` and `docker-compose.yml` with a volume mount so database data persists across restarts. You can run the whole app with a single command — either `./run_demo.sh` or `docker compose up --build`. Thanks for watching!"

---

## Submission Reminder

Send to **merina.k@eyerov.com**:
1. Your **GitHub repository link** (with this code + `README.md`)
2. Your **2–3 minute demo video** (Unlisted YouTube / Google Drive link with view access)

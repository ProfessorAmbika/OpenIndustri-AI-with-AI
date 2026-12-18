# OpenIndustri-AI

An interactive 3D industrial safety training game that runs in your browser.

You play a new worker on a fictional industrial site. You walk the site in first person, talk to your supervisor, inspect equipment and documents, and make a go / no-go decision. After that you answer a short knowledge check and see your results. Three missions are playable, one per industry:

| Industry | Mission | Your decision |
|----------|---------|---------------|
| Oil & Gas | **The Silent Pump** | Can maintenance start on a stopped pump? |
| Construction | **The Unsigned Tag** | Can you climb a scaffold that was changed overnight? |
| Heavy Manufacturing | **The Open Guard** | Can a CNC machine be started after a tool change? |

Everything runs **locally on your own computer**. There are no cloud services and no accounts with outside companies. The built-in **AI agents** (site-readiness recommendation, personal coach, cohort insights) run locally too; connecting a language model for plain-language explanations is optional (see [AI features](#ai-features)).

> ⚠️ **Training simulation only.** The safety content is a provisional teaching scenario that still needs review by a qualified safety expert. It is not a real procedure, and game scores are not a professional qualification.

---

## How it works (in one minute)

The project has two parts that run at the same time:

| Part | What it is | Runs on |
|------|------------|---------|
| **Backend** (`backend/`) | A Python (FastAPI) server. It handles logins, saves progress in a local SQLite file and checks every game action. | `http://127.0.0.1:8000` |
| **Frontend** (`frontend/`) | The game itself (Babylon.js + TypeScript), served by Vite. | `http://127.0.0.1:5173` ← **open this one** |

You will open **two terminal windows**, one for each part, and keep both running while you play.

---

## 1. Install the requirements (one time only)

You need **Python 3.11 or newer** and **Node.js 22 or newer**. Git is optional; it's only needed if you clone instead of downloading a ZIP.

### macOS

1. Open the **Terminal** app (press `⌘ Space`, type *Terminal*, press Enter).
2. Check what you already have:
   ```bash
   python3 --version
   node --version
   ```
   You need `Python 3.11` or higher and `v22` or higher.
3. If either is missing or too old, install it from the official site:
   - Python: <https://www.python.org/downloads/macos/>. Run the downloaded installer.
   - Node.js: <https://nodejs.org/>. Choose the **LTS** version and run the installer.

   (If you use [Homebrew](https://brew.sh/), `brew install python node` also works.)
4. Close Terminal, open it again, and repeat step 2 to confirm.

### Windows 10 / 11

1. Install **Python** from <https://www.python.org/downloads/windows/>.
   - ✅ On the first installer screen, **tick "Add python.exe to PATH"**. This is important.
2. Install **Node.js** from <https://nodejs.org/>. Choose the **LTS** version and keep the default options.
3. Open **PowerShell** (press the Windows key, type *PowerShell*, press Enter) and check:
   ```powershell
   python --version
   node --version
   ```
   You need `Python 3.11` or higher and `v22` or higher. If a command is "not recognized", restart your computer and try again.

> **Windows tip:** throughout this guide, Windows commands use `python`, while macOS commands use `python3`.

---

## 2. Get the project

Either download the project as a ZIP and unzip it, or clone it with Git:

```bash
git clone <repository-url> OpenIndustriAI
```

Then open a terminal **inside the project folder**:

- macOS: `cd ~/Desktop/OpenIndustriAI` (adjust to wherever you put it)
- Windows: `cd $HOME\Desktop\OpenIndustriAI`

---

## 3. Set up the backend (one time only)

This creates a private Python environment (`.venv`) inside `backend/` and installs the server's libraries into it.

**macOS**
```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
```

**Windows (PowerShell)**
```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
```

You don't need to "activate" the environment. The commands above and below call its Python directly.

---

## 4. Set up the frontend (one time only)

From the project folder:

```bash
cd frontend
npm install
```

This downloads the game's libraries into `frontend/node_modules` (a few hundred MB). It can take a few minutes the first time.

---

## 5. Run the project

You need **two terminals open at the same time**.

### Terminal 1: start the backend

**macOS**
```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

**Windows (PowerShell)**
```powershell
cd backend
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Wait until you see `Uvicorn running on http://127.0.0.1:8000`. On the very first start, it also creates the database file `backend/data/openindustri.db` and the demo accounts listed below.

### Terminal 2: start the frontend

Same command on macOS and Windows:

```bash
cd frontend
npm run dev
```

Wait until you see `Local: http://127.0.0.1:5173/`.

### Open the game

Go to **<http://127.0.0.1:5173>** in **Google Chrome** (recommended) or Safari.

### Stop the project

Press `Ctrl + C` in each terminal. Your progress is saved in `backend/data/openindustri.db` and will still be there next time.

---

## 6. Log in and play

These **demo accounts** are created automatically for local use:

| Username | Password | Use it for |
|----------|----------|------------|
| `trainee.dev` | `Trainee#2026` | Playing straight away. The profile is already set up. |
| `trainee.build` | `Trainee#2026` | Playing the **Construction** mission straight away. |
| `trainee.factory` | `Trainee#2026` | Playing the **Heavy Manufacturing** mission straight away. |
| `trainee.new` | `Trainee#2026` | Trying the full setup flow (industry → role → experience). |
| `admin.dev` | `Admin#2026` | Viewing all trainee results (use **Admin Login**). |

You can also create your own trainee account with **Trainee Login → Create an account**.

**To play a mission:**

1. Log in and click **Start Simulation**:
   - `trainee.dev` → *Hazard Recognition → Level 1* → **The Silent Pump** (Oil & Gas)
   - `trainee.build` → *Working at Heights → Level 1* → **The Unsigned Tag** (Construction)
   - `trainee.factory` → *Machine Guarding → Level 1* → **The Open Guard** (Heavy Manufacturing)
2. Click **Start mission**.
3. Click inside the 3D view to capture the mouse, then follow the objective in the top-left corner.

You can also switch any account to another industry under **Profile → Edit**.

### The missions

**The Unsigned Tag (Construction · Working at Heights · Level 1).** You are due to fit cable-tray brackets from scaffold SC-07 on the Block B building site. The night crew removed a guardrail to land materials. Check the scaffold, its **tag holder**, the **scaffold register and permit**, the open guardrail and the barricade, then decide whether you may climb. Scenarios rotate between *tag missing*, *tag out of date* and *register page unavailable*. The crane lifting zone is off-limits.

**The Open Guard (Heavy Manufacturing · Machine Guarding · Level 1).** Machining centre MC-14 is back from a tool change and the guard door is closed. Check the machine, its **HMI screen**, the **guard door and interlock switch** and the **job pack**, then decide whether the production run can start. Scenarios rotate between *interlock override still active*, *test signed for the wrong machine* and *test record unavailable*. The forklift aisle is off-limits to pedestrians.

Both missions use the same controls, toolbox, checklist, hints, knowledge check (5 questions) and AI coach as The Silent Pump, in English, Tamil and Hindi.

### Controls

| Key | Action |
|-----|--------|
| `W` `A` `S` `D` | Move (hold `Shift` to walk faster) |
| Mouse | Look around (click the view first) |
| `E` | Talk / inspect / use the highlighted object |
| `C` | Handheld checklist |
| `T` | Toolbox (`1` `2` `3` to switch tools quickly) |
| `M` | Bigger / smaller minimap |
| `I` | Mission instructions |
| `H` | Ask for a hint |
| `Esc` | Pause menu (restart, settings, exit) |

**Language:** use the **English / தமிழ் / हिन्दी** buttons on the welcome screen, the main menu or in Settings. The whole mission, including dialogue and the knowledge check, switches language.

If you refresh the page or exit mid-mission, use **Continue Training** in the main menu to pick up where you left off.

---

## AI features

OpenIndustri-AI includes three AI decision-support agents. They work **offline out of the box**; a language model is optional and only adds plain-language explanations.

| Agent | Who sees it | What it does |
|-------|-------------|--------------|
| **Site Readiness Agent** | Admin (**AI Site Readiness** panel) and trainee (**Site Readiness** tile) | Recommends whether a trainee can go to site: ✅ **Recommended for site**, ⚠️ **Recommended with supervision**, ⛔ **Not recommended for site** or ⏳ **Pending: not enough training**, with a 0–100 readiness score, a confidence level and the key reason. |
| **Coach Agent** | Trainee, on the results screen after each mission | Personal feedback: what went well, what to fix, and the next step (which scenario to try, which concepts to study, when to switch to the improvement pathway). |
| **Cohort Insights Agent** | Admin | Finds the concepts most trainees miss, scenarios that often lead to unsafe decisions, trainees who are stuck, and recommendations waiting for sign-off. |

### Built-in demo data

So the dashboards are never empty, the backend creates **16 demo trainees** across all three industries on first start, clearly marked **demo**. Their training history is produced by replaying scripted play through the real mission engine and scorer, so they have real sessions, event logs, knowledge-check answers and sign-offs. Together they cover every recommendation:

| Demo trainee | Story | Recommendation |
|---|---|---|
| Priya Raman, Mohammed Irfan | 3 safe, accurate attempts on different scenarios | ✅ Recommended for site |
| Anitha Devi | Perfect results, but a fresher | ⚠️ Recommended with supervision |
| Rahul Verma | Unsafe first attempt, then 2 safe ones | ⚠️ Recommended with supervision |
| Arjun Nair | Only one passing attempt | ⚠️ Recommended with supervision |
| Suresh Kumar | Good results, but 4 months old | ⚠️ Recommended with supervision |
| Karthik S | Unsafe go-ahead every time, failed quizzes | ⛔ Not recommended for site |
| Vikram Singh | Was ready, then made an unsafe decision | ⛔ Not recommended for site |
| Meena Joseph | Safe in the field, failed the knowledge check | ⛔ Not recommended for site |
| Lakshmi Priya | Has not trained yet | ⏳ Pending: not enough training |
| Joseph Antony *(construction)* | 3 safe scaffold checks | ✅ Recommended for site |
| Fatima Begum *(construction)* | 2 safe attempts, fresher | ⚠️ Recommended with supervision |
| Ravi Shankar *(construction)* | Climbed an untagged scaffold twice | ⛔ Not recommended for site |
| Deepak Yadav *(manufacturing)* | 3 safe pre-start checks | ✅ Recommended for site |
| Kavya Reddy *(manufacturing)* | Safe once, then started with the interlock overridden | ⛔ Not recommended for site |
| Sanjay Patil *(manufacturing)* | Safe in the hall, failed the knowledge check | ⛔ Not recommended for site |

- Usernames are `demo.priya`, `demo.karthik` and so on; the password for all of them is `Demo#2026`. Log in as one to see the trainee view with data.
- In the admin screen, use **Show demo trainees** to hide or show them, **Reset demo data** to recreate them with fresh dates, or **Remove demo data** to delete them. Real trainees are never touched.
- To turn demo data off completely, start the backend with `OI_SEED_DEMO_DATA=0`.

Real (dynamic) trainees appear in the same dashboard. A real trainee needs to **finish the mission and its knowledge check** before getting a recommendation. A fresher is at most "Recommended with supervision", and 2 passing attempts on 2 different scenarios are needed for "Recommended for site".

### How the readiness recommendation is decided

The verdict comes from a transparent rules engine (`backend/app/ai/readiness.py`) driven by a policy file (`shared/content/readiness_policy.json`). Every recommendation shows its reasons.

1. **Six weighted factors** make up the score: scenario performance (25%), safety behaviour (30%), safety knowledge (20%), hazard recognition (10%), independence (10%) and consistency (5%).
2. **Hard safety gates** force **Not ready**, whatever the score. Examples: an unsafe go-ahead decision in the latest attempt, a failed or missing knowledge check, a missed safety-critical concept (stop-work authority, isolation verification, "stopped is not safe"), or a required mission never passed.
3. **Caps** limit the verdict to **Supervised**. Examples: an unsafe decision in a recent earlier attempt, fewer than 2 passing attempts or scenario variants, a fresher profile, or training evidence older than 90 days.
4. Each verdict comes with a list of **recommended actions** (retry with a specific scenario, review concepts, practise without hints, buddy on first site visits, and so on).

Thresholds, weights and the list of safety-critical concepts are all in the policy file. **They are drafts and must be reviewed by a qualified safety lead before real use.**

### Supervisor sign-off (human in the loop)

The AI **only recommends**. In the admin screen, open a trainee with **Review**, click **Create assessment for sign-off**, then either **Endorse** the recommendation or **Override** it. An override needs a written justification of at least 15 characters, and the screen warns you when you make a decision more permissive than the AI's. Every assessment and decision is stored with the reviewer's name. If the trainee trains again, the old sign-off is marked **out of date**.

### Optional: plain-language explanations from a language model

Set these environment variables before starting the backend. Without them, everything above still works; only the "AI explanation" boxes are hidden.

| Variable | Values |
|----------|--------|
| `OI_AI_PROVIDER` | `none` (default), `anthropic`, `ollama` (local, free) or `openai_compatible` (LM Studio, vLLM, llama.cpp server…) |
| `OI_AI_MODEL` | Model name. Defaults: `claude-sonnet-5-5` (anthropic), `llama3.1` (ollama) |
| `OI_AI_API_KEY` or `ANTHROPIC_API_KEY` | API key, for `anthropic` or a secured `openai_compatible` server |
| `OI_AI_BASE_URL` | Server address for `ollama` / `openai_compatible` (defaults `http://127.0.0.1:11434` / `http://127.0.0.1:1234`) |
| `OI_AI_TIMEOUT` | Seconds to wait for the model (default 25) |

Example, fully local with [Ollama](https://ollama.com/) (macOS):
```bash
ollama pull llama3.1
cd backend
OI_AI_PROVIDER=ollama .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Windows (PowerShell):
```powershell
$env:OI_AI_PROVIDER = "ollama"
.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Safeguards built into the explanation step:
- The model receives **only pseudonymous training data** (scores, codes, concepts). No names, usernames or IDs are sent.
- The model **cannot change the verdict**. It must repeat the verdict it was given; if it does not, its text is thrown away.
- Replies are strictly validated, cached, and shown in the user's language (English, Tamil or Hindi), labelled as AI-written.

### AI API endpoints

| Method & path | Who | Purpose |
|---------------|-----|---------|
| `GET /api/ai/status` | any signed-in user | Which agents and model are active |
| `GET /api/ai/readiness/me` | trainee | Own readiness recommendation and sign-off status |
| `GET /api/ai/coach/{sessionId}?lang=en` | trainee | Coach feedback for one of your sessions |
| `GET /api/admin/readiness` | admin | Recommendation for every trainee |
| `GET /api/admin/readiness/{userId}` | admin | Full assessment and history |
| `POST /api/admin/readiness/{userId}/assess` | admin | Record an assessment for sign-off |
| `POST /api/admin/readiness/assessments/{id}/review` | admin | Endorse or override (with justification) |
| `GET /api/admin/insights?lang=en&narrative=1` | admin | Cohort insights |
| `GET /api/admin/demo` · `POST /api/admin/demo/reset` · `DELETE /api/admin/demo` | admin | Demo data status / reload / remove |

---

## 7. Run the tests (optional)

**Backend tests.** From `backend/`:
- macOS: `.venv/bin/python -m pytest`
- Windows: `.venv\Scripts\python -m pytest`

**Frontend unit tests and type checks.** From `frontend/`:
```bash
npm test
npm run typecheck
```

**Full browser tests.** These play the whole mission in English, Tamil and Hindi, including the unsafe path, refresh recovery and admin checks. From `frontend/`:
```bash
npx playwright install chromium   # one time only, downloads a test browser
npm run test:e2e
```
The browser tests start their own temporary backend (port 8011) and frontend (port 5183) with a throwaway database, so they never change your real progress. Stop the normal servers first only if those ports are busy.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| **"Cannot reach the local training server"** in the game | The backend isn't running. Start Terminal 1 (step 5) and refresh the page. |
| **`Port 8000 / 5173 is already in use`** | An old copy is still running. Close the other terminal, or restart your computer. |
| **`python` / `node` is not recognized (Windows)** | Re-run the installer and tick **Add to PATH** (Python), then restart your computer. |
| **`npm install` fails with an engine/version error** | Your Node.js is too old. Install the current **LTS** from <https://nodejs.org/>. |
| **Black screen or "3D graphics (WebGL) are not available"** | Use an up-to-date Chrome. In Chrome, go to **Settings → System** and turn on **Use graphics acceleration when available**, then restart Chrome. |
| **Mouse look doesn't work** | Click once inside the 3D view. If your browser blocks mouse capture, hold the **right mouse button** and drag, or use the **arrow keys**. |
| **No sound** | Browsers only allow sound after your first click. Click anywhere, and check the volume and mute options in **Settings**. |
| **Want to start fresh** | Stop the backend, delete `backend/data/openindustri.db`, and start it again. All progress and accounts are reset, and the demo accounts are recreated. |

---

## Project layout

```
OpenIndustriAI/
├── backend/            Python FastAPI server (login, progress, scoring, admin)
│   ├── app/            Server code
│   │   └── ai/         AI agents: readiness, coach, cohort insights, optional LLM narrator
│   ├── data/           Local SQLite database (created on first run)
│   └── tests/          Backend tests (pytest)
├── frontend/           The browser game (Babylon.js + TypeScript + Vite)
│   ├── src/game/       3D worlds (petrochem, construction, factory), player, HUD, dialogue, story flow
│   ├── src/ui/         Menus and screens
│   ├── src/i18n/       English, Tamil and Hindi text
│   ├── tests/          Unit tests (Vitest)
│   └── e2e/            Full browser tests (Playwright)
└── shared/             Content used by both parts
    ├── missions/       Mission definitions (steps, rules, dialogue, variants)
    ├── content/        Question bank, reference list, industry catalogues, readiness policy
    └── test-vectors/   Scenarios that both mission engines must agree on
```

---

## Current status

- **Playable (Level 1, all three languages, three rotating scenario variants each):**
  - *The Silent Pump* — Oil & Gas, Mechanical Maintenance Technician (petrochemical plant world).
  - *The Unsigned Tag* — Construction, Working at Heights: Site, Scaffolding, Welding, Electrical and Site Safety Technicians (building-site world).
  - *The Open Guard* — Heavy Manufacturing, Machine Guarding: CNC and Production Operators, Mechanical Maintenance, Quality and Safety Technicians (machining-hall world).
- **Not yet playable:** every other category and level is shown as **Upcoming**.
- **AI agents:** site-readiness recommendation with supervisor sign-off, personal coach and cohort insights, in all three languages. The readiness policy is a draft awaiting safety-expert review.
- **Content review:** the safety rules, knowledge-check questions and references are drafts marked *UNVERIFIED — not for authoritative assessment*. The Tamil and Hindi texts are draft translations awaiting native-speaker review.

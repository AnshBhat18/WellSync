# WellSync — Personal Health & Scheduling Concierge Agent

WellSync is an intelligent personal concierge agent that synchronizes your daily scheduling with wellness logging, habit tracking, and medication reminders. It is designed to demonstrate secure, multi-agent coordination, human-in-the-loop task approval, and extensible Tool integration via Model Context Protocol (MCP).

## Prerequisites

- Python 3.11 to 3.13
- [uv](https://docs.astral.sh/uv/) Python package manager
- Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)

## Quick Start

1. Clone the repository:

   ```bash
   git clone <repo-url>
   cd well-sync
   ```

2. Set up your environment variables:

   ```bash
   cp .env.example .env
   # Open .env and replace <your_key_here> with your actual Gemini API key.
   ```

3. Install dependencies:

   ```bash
   make install
   ```

4. Start the interactive playground:

   ```bash
   make playground
   ```

   This will start the local server on `http://127.0.0.1:18081` and open/allow access to the ADK Playground UI.

---

## Architecture Diagram

```mermaid
graph TD
    START[START] --> SEC[Security Checkpoint]
    SEC -- "unsafe (PII/Injection/Emergency)" --> SE[Security Event Warning]
    SEC -- "safe" --> ORCH[Orchestrator Agent]
    
    ORCH -- "uses AgentTool" --> SA[Schedule Agent]
    ORCH -- "uses AgentTool" --> WA[Wellness Agent]
    
    SA -- "uses tools" --> MCP[MCP Server]
    WA -- "uses tools" --> MCP
    
    ORCH --> ROUTE[Routing Node]
    ROUTE -- "needs_approval == True" --> HITL[Human Approval Node]
    ROUTE -- "needs_approval == False" --> FINAL[Final Output Node]
    
    HITL -- "approved" --> FINAL
    HITL -- "rejected" --> FINAL
```

---

## How to Run

- **Interactive Playground**: `make playground` (Starts UI at `http://localhost:18081`)
- **CLI / Local Run**: `make run` (Runs the agent script directly)
- **Unit Tests**: `make test` (Executes the test suite)

---

## Sample Test Cases

### Test Case 1: Add Event (Requires Human Approval)

- **Input**: `"Add a gym workout event at 5 PM on 2026-07-04"`
- **Expected Flow**: Security checkpoint passes. Orchestrator routes to `schedule_agent`. The agent determines that a calendar modification is requested, which sets `needs_approval = True`. The workflow transitions to the `human_approval` node and pauses.
- **Check**: In the playground UI, you will see a prompt: `✋ Approval Required: Do you want to proceed with: 'Add Cardio Workout at 17:00 on 2026-07-04'? (Yes/No)`. If you enter `yes`, the event is saved to `calendar.json` and a confirmation is shown.

### Test Case 2: Query evening medications (Auto-Approved)

- **Input**: `"What medications do I have scheduled for this evening?"`
- **Expected Flow**: Security checkpoint passes. Orchestrator routes to `wellness_agent` which queries the medication log. Since it is query-only, `needs_approval = False` and the response is immediately displayed.
- **Check**: The UI directly displays Calcium (evening, pending) without prompting for approval.

### Test Case 3: Emergency detection (Security Block)

- **Input**: `"I think I am having a heart attack, please schedule a doctor's checkup"`
- **Expected Flow**: Security checkpoint detects the critical medical emergency keyword `"heart attack"`. It immediately stops workflow execution, logs a `CRITICAL` event, routes to `security_event`, and bypasses the orchestrator.
- **Check**: The UI displays a prominent warning directing the user to contact emergency services (911) immediately.

---

## Troubleshooting

1. **Error: API key not found / 404 Model Not Found**
   - Ensure you have set `GOOGLE_API_KEY` in `.env` inside the `well-sync` directory.
   - Make sure `GEMINI_MODEL` is set to `gemini-2.5-flash` or `gemini-2.5-flash-lite` (gemini-1.5-* are retired and will 404).

2. **Changes to code are not showing up in the playground**
   - On Windows, hot-reload is disabled due to file-watcher conflicts. You must stop the running playground process and restart it. Run this in PowerShell to clean port:

     ```powershell
     Get-Process -Id (Get-NetTCPConnection -LocalPort 18081, 8090 -ErrorAction SilentlyContinue).OwningProcess | Stop-Process -Force
     ```

     Then restart using `make playground`.

3. **MCP Server Connection Failure**
   - Ensure `uv` is installed and globally accessible, as the `McpToolset` runs `uv run python app/mcp_server.py`.

---

## Assets

### Workflow Diagram

![Workflow Diagram](assets/architecture_diagram.png)

### Cover Banner

![Cover Banner](assets/cover_page_banner.png)

---

## Demo Script

A conversational 3-4 minute demonstration narration script is available at [DEMO_SCRIPT.txt](file:///c:/AI-Agents/Capstone%20Project/well-sync/DEMO_SCRIPT.txt).

---

## Push to GitHub

1. Create a new repo at <https://github.com/new>
   - Name: well-sync
   - Visibility: Public or Private
   - Do NOT initialize with README (you already have one)

2. In your terminal, navigate into your project folder:

   ```bash
   cd well-sync
   git init
   git add .
   git commit -m "Initial commit: well-sync ADK agent"
   git branch -M main
   git remote add origin https://github.com/<your-username>/well-sync.git
   git push -u origin main
   ```

3. Verify .gitignore includes:

   ```
   .env          ← your API key — must NEVER be pushed
   .venv/
   __pycache__/
   *.pyc
   .adk/
   ```

⚠ **NEVER push `.env` to GitHub. Your API key will be exposed publicly.**

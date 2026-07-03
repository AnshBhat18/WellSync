# Capstone Project Submission Writeup — WellSync

## 1. Problem Statement
Many individuals struggle to coordinate their busy daily schedules with health and wellness routines, leading to missed workouts, forgotton medications, and unmanaged symptoms. Health management tools are typically fragmented—calendar events sit in one app while symptom logs and medication lists sit in another. WellSync addresses this by providing a unified, conversational personal concierge that synchronizes daily scheduling with personal health logging, habit tracking, and medication compliance, ensuring a cohesive approach to daily wellness.

## 2. Solution Architecture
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

## 3. Concepts Used
- **ADK Workflow**: The entire application flow is modeled as a stateful graph using the ADK 2.0 `Workflow` API in `app/agent.py`.
- **LlmAgent**: Used for specialized sub-agents: `orchestrator`, `schedule_agent`, and `wellness_agent` in `app/agent.py`.
- **AgentTool**: Used by the `orchestrator` to delegate calendar and health actions to specialized sub-agents.
- **MCP Server**: Implemented using python `mcp` FastMCP in `app/mcp_server.py` to interface with our JSON-based schedule and wellness databases.
- **Security Checkpoint**: The entry point function node `security_checkpoint` in `app/agent.py` evaluates all inputs for PII, injections, and emergency events.
- **Agents CLI**: Project created, managed, and locally tested using the `agents-cli` tool suite.

## 4. Security Design
- **PII Scrubbing**: Regex filters automatically scan user prompts for sensitive data (SSNs, phone numbers, and email addresses) and redact them before they reach the LLM, protecting user privacy.
- **Prompt Injection Prevention**: Detects malicious system prompt override keywords, aborting execution immediately to prevent prompt hijacking.
- **Emergency Medical Rule**: Scans user input for critical life-threatening conditions (e.g., chest pain, stroke symptoms). If matched, it stops execution and routes to a high-priority warning message advising the user to dial 911 immediately.
- **Structured JSON Audit Logs**: Decisions and security evaluations are logged in JSON format detailing severity levels (INFO/WARNING/CRITICAL) for security audits.

## 5. MCP Server Design
The Model Context Protocol (MCP) server in `app/mcp_server.py` exposes the following tools:
1. `get_schedule`: Reads calendar entries for a date, ensuring the agent has access to upcoming schedules.
2. `add_schedule_item`: Appends a new calendar item, allowing the agent to book events.
3. `get_wellness_logs`: Retrieves historical fitness and symptom entries by category.
4. `log_wellness_data`: Records new fitness achievements or symptoms.
5. `check_medications`: Validates daily medication compliance lists for a time of day.
6. `mark_medication_taken`: Marks specific medications as completed.

## 6. Human-in-the-Loop (HITL) Flow
To protect users from unintended calendar alterations or false medication compliance logging:
- Any modification query (adding a calendar item or checking off a medication) sets `needs_approval = True`.
- The `human_approval` node interrupts execution, yielding a `RequestInput` payload to ask for user confirmation.
- Only after the user inputs a confirmation (e.g., "yes") does the node execute the underlying database modification tool and commit changes.

## 7. Demo Walkthrough
1. **Adding an Event**: Send `"Add a gym workout event at 5 PM on 2026-07-04"`. Observe the workflow route through `security_checkpoint` -> `orchestrator` -> `routing_node` (identifies a scheduling modification) -> `human_approval` (pauses and asks for confirmation). Confirm with `"yes"`, and see the event successfully logged to the database.
2. **Checking Medications**: Send `"What medications are scheduled for the evening?"`. Observe the orchestrator immediately routing to `wellness_agent`, returning Calcium, and completing the workflow without pausing for approval since it's a read-only query.
3. **Emergency Check**: Send `"I think I'm having a stroke"`. Observe the `security_checkpoint` immediately logging a `CRITICAL` audit log, bypassing the orchestrator, and returning the emergency help contact details.

## 8. Impact / Value Statement
WellSync serves busy individuals, elderly patients, or anyone looking to lead a healthier life. By combining cognitive calendar scheduling with structured health compliance tools, it reduces application fatigue, improves medication compliance, and introduces guardrails (security and human approval) that make AI-driven concierge agents safe and reliable for daily wellness coordination.

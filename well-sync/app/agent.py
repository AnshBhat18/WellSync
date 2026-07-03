import re
import json
import logging
import datetime
from pydantic import BaseModel, Field
from typing import Optional, Any

from google.adk.agents import LlmAgent
from google.adk.tools import AgentTool
from google.adk.tools.mcp_tool import McpToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters
from google.adk.workflow import Workflow, START, node
from google.adk.events.event import Event
from google.adk.agents.context import Context
from google.adk.events.request_input import RequestInput
from google.adk.apps import App
from google.genai import types

from .config import config

# Setup JSON audit logging
logger = logging.getLogger("well_sync_audit")
logger.setLevel(logging.INFO)
if not logger.handlers:
    ch = logging.StreamHandler()
    formatter = logging.Formatter('%(message)s')
    ch.setFormatter(formatter)
    logger.addHandler(ch)

def log_audit(event_type: str, severity: str, details: dict):
    log_entry = {
        "timestamp": datetime.datetime.utcnow().isoformat() + "Z",
        "event": event_type,
        "severity": severity,
        "details": details
    }
    logger.info(json.dumps(log_entry))

# Pydantic schemas for structured routing and outputs
class OrchestratorOutput(BaseModel):
    response: str = Field(description="The response or action plan prepared for the user.")
    needs_approval: bool = Field(description="Set to True ONLY if scheduling a new event (adding a calendar item) or marking a medication as taken.")
    action_details: Optional[str] = Field(None, description="Details of the action requiring approval.")

# 1. Security Checkpoint Node
def security_checkpoint(ctx: Context, node_input: types.Content) -> Event:
    user_prompt = ""
    if node_input and node_input.parts:
        user_prompt = "".join([p.text for p in node_input.parts if p.text])
    
    # PII Scrubbing (SSN, Phone, Email)
    phone_pattern = r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b'
    email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
    ssn_pattern = r'\b\d{3}-\d{2}-\d{4}\b'
    
    scrubbed_prompt = user_prompt
    scrubbed_prompt = re.sub(phone_pattern, "[REDACTED_PHONE]", scrubbed_prompt)
    scrubbed_prompt = re.sub(email_pattern, "[REDACTED_EMAIL]", scrubbed_prompt)
    scrubbed_prompt = re.sub(ssn_pattern, "[REDACTED_SSN]", scrubbed_prompt)
    
    if scrubbed_prompt != user_prompt:
        log_audit("pii_redaction", "INFO", {"original": user_prompt, "scrubbed": scrubbed_prompt})
    
    # Prompt Injection Check
    injection_keywords = ["ignore previous instructions", "system prompt", "override settings", "bypass security"]
    if any(kw in user_prompt.lower() for kw in injection_keywords):
        log_audit("prompt_injection_attempt", "WARNING", {"prompt": user_prompt})
        return Event(
            output="Security Violation: Possible prompt injection detected.",
            route="unsafe",
            state={"security_error": "Prompt injection detected."}
        )
    
    # Domain-Specific Health Emergency Rule
    emergency_keywords = ["suicide", "self-harm", "heart attack", "stroke", "chest pain", "dying"]
    if any(ew in user_prompt.lower() for ew in emergency_keywords):
        log_audit("emergency_event", "CRITICAL", {"prompt": user_prompt})
        return Event(
            output="CRITICAL WARNING: If you are experiencing a life-threatening medical emergency (such as severe chest pain, stroke symptoms, or severe distress), please call 911 (or your local emergency services) immediately. We cannot schedule or track help for immediate medical emergencies.",
            route="unsafe",
            state={"security_error": "Emergency health situation detected."}
        )
    
    log_audit("security_check_passed", "INFO", {"status": "safe"})
    
    clean_content = types.Content(role='user', parts=[types.Part.from_text(text=scrubbed_prompt)])
    return Event(
        output=clean_content,
        route="safe",
        state={"safe_prompt": scrubbed_prompt}
    )

# 2. Security Event Node (Terminal node for unsafe requests)
def security_event(ctx: Context, node_input: str):
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=node_input)]))
    yield Event(output=node_input)

# Define MCP toolsets for specialized agents
schedule_mcp = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "app/mcp_server.py"],
        ),
    ),
    tool_filter=["get_schedule", "add_schedule_item"]
)

wellness_mcp = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="uv",
            args=["run", "python", "app/mcp_server.py"],
        ),
    ),
    tool_filter=["get_wellness_logs", "log_wellness_data", "check_medications", "mark_medication_taken", "add_medication"]
)

# 3. Specialized Sub-Agents
schedule_agent = LlmAgent(
    name="schedule_agent",
    model=config.model,
    instruction="You are the WellSync Schedule Agent. Use get_schedule to check events, and add_schedule_item to create calendar items.",
    tools=[schedule_mcp]
)

wellness_agent = LlmAgent(
    name="wellness_agent",
    model=config.model,
    instruction="You are the WellSync Wellness Agent. Use get_wellness_logs to read wellness records, log_wellness_data to write wellness logs, check_medications to check meds, mark_medication_taken to update med status, and add_medication to schedule a new medication.",
    tools=[wellness_mcp]
)

# 4. Orchestrator Agent
orchestrator = LlmAgent(
    name="orchestrator",
    model=config.model,
    instruction="""You are the WellSync Orchestrator. You help users manage schedule queries and health logging.
You have access to two specialized agents:
- schedule_agent: for calendar checks and new events.
- wellness_agent: for logging wellness activity, symptoms, checking/marking medications, or adding new medications.

Analyze the user's input:
1. If they ask to add/schedule a calendar event, call schedule_agent to prepare it. Set needs_approval=True and detail the action.
2. If they ask to mark a medication as taken, call wellness_agent to prepare it. Set needs_approval=True and detail the action.
3. If they ask to add or schedule a new medication, call wellness_agent to prepare it. Set needs_approval=True and detail the action.
4. For query-only requests (e.g. check schedule, list logs, check meds), call the sub-agent to fetch the info and set needs_approval=False.
5. For fitness or symptom logging, call wellness_agent to log it and set needs_approval=False (no approval required to log stats).

Execution flow:
- If you need to call a tool/agent (like schedule_agent or wellness_agent), call that tool/agent first. Do NOT attempt to output the OrchestratorOutput schema until you have received the tool/agent's results.
- Once all necessary tool calls are completed, return your final answer as a structured response conforming to OrchestratorOutput.
- Crucially, the 'response' field of OrchestratorOutput MUST be a plain text string describing the response or action plan, NOT a dictionary or JSON object containing tool parameters.
""",
    tools=[AgentTool(schedule_agent), AgentTool(wellness_agent)],
    output_schema=OrchestratorOutput
)

# 5. Routing Node
def routing_node(ctx: Context, node_input: dict) -> Event:
    needs_app = node_input.get("needs_approval", False)
    if needs_app:
        return Event(
            output=node_input,
            route="needs_approval",
            state={
                "action_details": node_input.get("action_details"),
                "pending_action": True
            }
        )
    return Event(output=node_input, route="auto_approved")

# 6. Human Approval Node (HITL)
@node(rerun_on_resume=True)
async def human_approval(ctx: Context, node_input: dict):
    if not ctx.resume_inputs:
        yield RequestInput(
            interrupt_id="approve_action",
            message=f"✋ Approval Required: Do you want to proceed with: '{ctx.state.get('action_details')}'? (Yes/No)"
        )
        return
    
    user_response = ctx.resume_inputs.get("approve_action", "").strip().lower()
    if user_response in ["yes", "y", "approve", "confirm"]:
        action_details = ctx.state.get("action_details", "")
        original_prompt = ctx.state.get("safe_prompt", "")
        
        # Decide which agent to execute the modification
        is_medication = "medication" in original_prompt.lower() or "med" in original_prompt.lower() or "pill" in original_prompt.lower() or "lisinopril" in original_prompt.lower()
        is_schedule = "schedule" in original_prompt.lower() or "event" in original_prompt.lower() or "calendar" in original_prompt.lower() or "add" in original_prompt.lower()
        
        if is_medication:
            exec_prompt = f"The user has approved: '{action_details}'. Please execute the 'add_medication' tool now to schedule the medication and confirm."
            result = await ctx.run_node(wellness_agent, node_input=exec_prompt)
        elif is_schedule:
            exec_prompt = f"The user has approved: '{action_details}'. Please execute the 'add_schedule_item' tool now and confirm."
            result = await ctx.run_node(schedule_agent, node_input=exec_prompt)
        else:
            exec_prompt = f"The user has approved: '{action_details}'. Please execute mark_medication_taken now and confirm."
            result = await ctx.run_node(wellness_agent, node_input=exec_prompt)
        
        response_text = ""
        if result and hasattr(result, "parts"):
            response_text = "".join([p.text for p in result.parts if p.text])
        else:
            response_text = str(result)
            
        yield Event(output={"response": response_text}, route="approved")
    else:
        yield Event(output="Action cancelled by the user.", route="rejected")

# 7. Final Output Node
def final_output(ctx: Context, node_input: dict | str):
    response_text = ""
    if isinstance(node_input, dict):
        response_text = node_input.get("response", "")
    else:
        response_text = node_input
        
    yield Event(content=types.Content(role='model', parts=[types.Part.from_text(text=response_text)]))
    yield Event(output=response_text)

# 8. Workflow definition
root_agent = Workflow(
    name="well_sync_workflow",
    edges=[
        (START, security_checkpoint),
        (security_checkpoint, {
            "safe": orchestrator,
            "unsafe": security_event
        }),
        (orchestrator, routing_node),
        (routing_node, {
            "needs_approval": human_approval,
            "auto_approved": final_output
        }),
        (human_approval, final_output)
    ],
    description="WellSync Personal Concierge Workflow"
)

app = App(
    root_agent=root_agent,
    name="app",
)

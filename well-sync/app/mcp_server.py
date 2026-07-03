import os
import json
import datetime
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("WellSync Server")

# Paths for persistence
CALENDAR_FILE = os.path.join(os.path.dirname(__file__), "..", "calendar.json")
WELLNESS_FILE = os.path.join(os.path.dirname(__file__), "..", "wellness.json")

# Seed data if files do not exist
DEFAULT_CALENDAR = {
    "2026-07-04": [
        {"time": "08:00", "title": "Morning Run", "description": "Jog 5k in the park"},
        {"time": "12:00", "title": "Lunch with Sarah", "description": "Discuss weekend plans"},
        {"time": "18:00", "title": "Cardio Workout", "description": "Gym training session"}
    ]
}

DEFAULT_WELLNESS = {
    "medications": [
        {"name": "Multivitamin", "time": "morning", "status": "pending"},
        {"name": "Omega-3", "time": "morning", "status": "pending"},
        {"name": "Calcium", "time": "evening", "status": "pending"}
    ],
    "logs": [
        {"timestamp": "2026-07-03T08:30:00", "category": "fitness", "detail": "Ran 5km in 28 mins"},
        {"timestamp": "2026-07-03T22:00:00", "category": "symptom", "detail": "Mild headache, drank water"}
    ]
}

def load_json(filepath, default_val):
    if not os.path.exists(filepath):
        with open(filepath, "w") as f:
            json.dump(default_val, f, indent=2)
        return default_val
    try:
        with open(filepath, "r") as f:
            return json.load(f)
    except Exception:
        return default_val

def save_json(filepath, data):
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

@mcp.tool()
def get_schedule(date: str) -> str:
    """Retrieve schedule and calendar events for a specific date (YYYY-MM-DD format)."""
    cal = load_json(CALENDAR_FILE, DEFAULT_CALENDAR)
    events = cal.get(date, [])
    if not events:
        return f"No events scheduled for {date}."
    return json.dumps(events, indent=2)

@mcp.tool()
def add_schedule_item(date: str, time: str, title: str, description: str) -> str:
    """Add a new calendar event for a specific date and time."""
    cal = load_json(CALENDAR_FILE, DEFAULT_CALENDAR)
    if date not in cal:
        cal[date] = []
    
    new_event = {"time": time, "title": title, "description": description}
    cal[date].append(new_event)
    # Sort events by time
    cal[date].sort(key=lambda x: x["time"])
    save_json(CALENDAR_FILE, cal)
    return f"Successfully added event: '{title}' at {time} on {date}."

@mcp.tool()
def get_wellness_logs(category: str) -> str:
    """Retrieve wellness logs filtered by category ('fitness', 'symptom', 'diet', 'sleep', or 'all')."""
    wellness = load_json(WELLNESS_FILE, DEFAULT_WELLNESS)
    logs = wellness.get("logs", [])
    if category.lower() != "all":
        logs = [log for log in logs if log.get("category", "").lower() == category.lower()]
    
    if not logs:
        return f"No wellness logs found for category '{category}'."
    return json.dumps(logs, indent=2)

@mcp.tool()
def log_wellness_data(category: str, detail: str) -> str:
    """Log fitness activity, symptoms, dietary information, or sleep details."""
    wellness = load_json(WELLNESS_FILE, DEFAULT_WELLNESS)
    new_log = {
        "timestamp": datetime.datetime.now().isoformat(),
        "category": category,
        "detail": detail
    }
    wellness["logs"].append(new_log)
    save_json(WELLNESS_FILE, wellness)
    return f"Successfully logged {category} data: '{detail}'."

@mcp.tool()
def check_medications(time_of_day: str) -> str:
    """Check medication compliance and schedule for a specific time of day ('morning', 'afternoon', 'evening')."""
    wellness = load_json(WELLNESS_FILE, DEFAULT_WELLNESS)
    meds = wellness.get("medications", [])
    filtered_meds = [m for m in meds if m.get("time", "").lower() == time_of_day.lower()]
    if not filtered_meds:
        return f"No medications scheduled for {time_of_day}."
    return json.dumps(filtered_meds, indent=2)

@mcp.tool()
def mark_medication_taken(name: str, time_of_day: str) -> str:
    """Mark a specific medication as taken for the given time of day."""
    wellness = load_json(WELLNESS_FILE, DEFAULT_WELLNESS)
    meds = wellness.get("medications", [])
    updated = False
    for m in meds:
        if m.get("name", "").lower() == name.lower() and m.get("time", "").lower() == time_of_day.lower():
            m["status"] = "taken"
            updated = True
    if updated:
        save_json(WELLNESS_FILE, wellness)
        return f"Successfully marked medication '{name}' as taken for {time_of_day}."
    return f"Medication '{name}' for {time_of_day} not found in schedule."

@mcp.tool()
def add_medication(name: str, time_of_day: str) -> str:
    """Add a new medication to the compliance schedule list for a specific time of day."""
    wellness = load_json(WELLNESS_FILE, DEFAULT_WELLNESS)
    meds = wellness.get("medications", [])
    # Check if already exists
    for m in meds:
        if m.get("name", "").lower() == name.lower() and m.get("time", "").lower() == time_of_day.lower():
            return f"Medication '{name}' is already scheduled for {time_of_day}."
    
    new_med = {"name": name, "time": time_of_day, "status": "pending"}
    meds.append(new_med)
    save_json(WELLNESS_FILE, wellness)
    return f"Successfully scheduled medication: '{name}' for {time_of_day}."

if __name__ == "__main__":
    mcp.run()

"""Data persistence layer for work sessions."""

import json
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Any

import sys
sys.path.insert(0, str(Path(__file__).parent))
from config import get_data_file


class DataStore:
    """Thread-safe JSON storage for work data."""
    
    def __init__(self):
        self.data_file = get_data_file()
        self.lock = threading.RLock()
        self.data = self._load_data()
    
    def _load_data(self) -> Dict[str, Any]:
        """Load data from JSON file or create new structure."""
        if self.data_file.exists():
            try:
                with open(self.data_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return self._default_structure()
        return self._default_structure()
    
    def _default_structure(self) -> Dict[str, Any]:
        """Return default data structure."""
        return {
            "tasks": {},  # task_name -> {"sessions": [...]}
            "last_used_task": None,
        }
    
    def save(self) -> bool:
        """Save data to JSON file (thread-safe)."""
        with self.lock:
            try:
                self.data_file.parent.mkdir(parents=True, exist_ok=True)
                with open(self.data_file, 'w') as f:
                    json.dump(self.data, f, indent=2, default=str)
                return True
            except IOError as e:
                print(f"Error saving data: {e}")
                return False
    
    def add_task(self, task_name: str) -> bool:
        """Add a new task."""
        with self.lock:
            if task_name not in self.data["tasks"]:
                self.data["tasks"][task_name] = {"sessions": []}
                self.data["last_used_task"] = task_name
                return True
            return False
    
    def start_session(self, task_name: str, start_time: datetime) -> bool:
        """Start a new session for a task."""
        with self.lock:
            if task_name not in self.data["tasks"]:
                self.add_task(task_name)
            
            self.data["tasks"][task_name]["sessions"].append({
                "start": start_time.isoformat(),
                "end": None,
                "duration_seconds": 0,
            })
            self.data["last_used_task"] = task_name
            return True
    
    def end_session(self, task_name: str, end_time: datetime) -> bool:
        """End the current session for a task."""
        with self.lock:
            if task_name not in self.data["tasks"]:
                return False
            
            sessions = self.data["tasks"][task_name]["sessions"]
            if not sessions:
                return False
            
            # Find last active session (no end time)
            for session in reversed(sessions):
                if session["end"] is None:
                    start = datetime.fromisoformat(session["start"])
                    duration = int((end_time - start).total_seconds())
                    session["end"] = end_time.isoformat()
                    session["duration_seconds"] = duration
                    return True
            
            return False
    
    def add_manual_session(self, task_name: str, date: str, hours: int, minutes: int, start_time: str | None = None) -> bool:
        """Add a manually recorded session.

        If start_time is provided ("HH:MM"), the session start will be that datetime and
        the end will be start + duration. Otherwise session defaults to the date at midnight.
        """
        with self.lock:
            if task_name not in self.data["tasks"]:
                self.add_task(task_name)

            duration_seconds = hours * 3600 + minutes * 60

            # Parse session start datetime
            try:
                if start_time:
                    session_dt = datetime.strptime(f"{date} {start_time}", "%d-%m-%Y %H:%M")
                else:
                    session_dt = datetime.strptime(date, "%d-%m-%Y")
            except Exception:
                # Invalid date/time format
                return False

            start_iso = session_dt.isoformat()
            end_dt = session_dt + timedelta(seconds=duration_seconds)

            self.data["tasks"][task_name]["sessions"].append({
                "start": start_iso,
                "end": end_dt.isoformat(),
                "duration_seconds": duration_seconds,
            })
            return True
    
    def delete_session(self, task_name: str, session_index: int) -> bool:
        """Delete a specific session."""
        with self.lock:
            if task_name not in self.data["tasks"]:
                return False
            
            sessions = self.data["tasks"][task_name]["sessions"]
            if 0 <= session_index < len(sessions):
                sessions.pop(session_index)
                return True
            return False

    def delete_task(self, task_name: str) -> bool:
        """Delete an entire task and its sessions."""
        with self.lock:
            if task_name in self.data["tasks"]:
                self.data["tasks"].pop(task_name)
                # If last_used_task was this, clear it
                if self.data.get("last_used_task") == task_name:
                    self.data["last_used_task"] = None
                return True
            return False
    
    def get_tasks(self) -> List[str]:
        """Get list of all task names."""
        with self.lock:
            return list(self.data["tasks"].keys())
    
    def get_last_used_task(self) -> str:
        """Get the last used task name."""
        with self.lock:
            return self.data.get("last_used_task")
    
    def get_active_tasks(self) -> List[str]:
        """Get list of currently active tasks (running sessions)."""
        with self.lock:
            active = []
            for task_name, task_data in self.data["tasks"].items():
                for session in task_data["sessions"]:
                    if session["end"] is None:
                        active.append(task_name)
                        break
            return active
    
    def get_todays_sessions(self) -> List[tuple]:
        """Get all sessions from today with task names."""
        today = datetime.now().date()
        sessions_list = []
        
        with self.lock:
            for task_name, task_data in self.data["tasks"].items():
                for idx, session in enumerate(task_data["sessions"]):
                    session_date = datetime.fromisoformat(session["start"]).date()
                    if session_date == today:
                        sessions_list.append((task_name, idx, session))
        
        # Sort so the newest sessions are first (latest start time first)
        try:
            sessions_list.sort(key=lambda tup: datetime.fromisoformat(tup[2]["start"]), reverse=True)
        except Exception:
            # Fallback: leave original order if any parse issues
            pass

        return sessions_list
    
    def get_weekly_summary(self, week_offset: int = 0) -> Dict[str, Dict[str, int]]:
        """
        Get summary of hours by task and day for a given week.
        Returns: {task_name: {day_date: total_seconds, ...}, ...}
        """
        from datetime import timedelta
        
        today = datetime.now().date()
        week_start = today - timedelta(days=today.weekday()) + timedelta(weeks=week_offset)
        week_end = week_start + timedelta(days=6)
        
        summary = {}
        
        with self.lock:
            for task_name, task_data in self.data["tasks"].items():
                task_summary = {}
                for day_offset in range(7):
                    current_day = week_start + timedelta(days=day_offset)
                    task_summary[current_day.isoformat()] = 0
                
                for session in task_data["sessions"]:
                    session_date = datetime.fromisoformat(session["start"]).date()
                    if week_start <= session_date <= week_end:
                        date_key = session_date.isoformat()
                        task_summary[date_key] += session["duration_seconds"]
                
                summary[task_name] = task_summary
        
        return summary


# Global data store instance
_store = None


def get_store() -> DataStore:
    """Get or create the global data store."""
    global _store
    if _store is None:
        _store = DataStore()
    return _store

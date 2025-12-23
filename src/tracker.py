"""Core time tracking logic."""

from datetime import datetime
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from storage import get_store


class TimeTracker:
    """Manages task timing and session tracking."""
    
    def __init__(self):
        self.store = get_store()
    
    def add_task(self, task_name: str) -> bool:
        """Create a new task."""
        success = self.store.add_task(task_name)
        if success:
            self.store.save()
        return success
    
    def start_task(self, task_name: str) -> bool:
        """Start timing a task."""
        success = self.store.start_session(task_name, datetime.now())
        if success:
            self.store.save()
        return success
    
    def stop_task(self, task_name: str) -> bool:
        """Stop timing a task."""
        success = self.store.end_session(task_name, datetime.now())
        if success:
            self.store.save()
        return success
    
    def add_manual_session(self, task_name: str, date_str: str, hours: int, minutes: int, start_time: str | None = None) -> bool:
        """Add a manually recorded work session. Accepts optional start_time in HH:MM."""
        success = self.store.add_manual_session(task_name, date_str, hours, minutes, start_time)
        if success:
            self.store.save()
        return success
    
    def delete_session(self, task_name: str, session_index: int) -> bool:
        """Delete a recorded session."""
        success = self.store.delete_session(task_name, session_index)
        if success:
            self.store.save()
        return success

    def delete_task(self, task_name: str) -> bool:
        """Delete a task entirely."""
        success = self.store.delete_task(task_name)
        if success:
            self.store.save()
        return success
    
    def get_tasks(self) -> list:
        """Get all task names."""
        return self.store.get_tasks()
    
    def get_active_tasks(self) -> list:
        """Get currently running tasks."""
        return self.store.get_active_tasks()
    
    def get_last_used_task(self) -> str:
        """Get the last task that was started."""
        return self.store.get_last_used_task()
    
    def get_todays_sessions(self) -> list:
        """Get all sessions from today."""
        return self.store.get_todays_sessions()
    
    def get_weekly_summary(self, week_offset: int = 0) -> dict:
        """Get weekly summary by task and day."""
        return self.store.get_weekly_summary(week_offset)

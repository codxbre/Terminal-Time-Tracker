"""Main Textual TUI application for time tracking."""

import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from textual.app import ComposeResult
from textual.containers import Vertical, Horizontal
from textual.widgets import Static, Input, Button, Label, ListItem, ListView
from textual.screen import Screen
from textual.binding import Binding

from tracker import TimeTracker


class HeaderBar(Static):
    """Display available keybinds."""
    
    def render(self) -> str:
        # Keep header simple and visible across themes
        return (
            "[bold white] [T] New Task | [S] Start/Stop | [A] Manual Add | [D] Delete Session | [←] Prev | [→] Next [/bold white]"
        )


class WeeklyTable(Static):
    """Display weekly summary of work hours in a formatted table."""
    
    def __init__(self, tracker: TimeTracker, week_offset: int = 0):
        super().__init__()
        self.tracker = tracker
        self.week_offset = week_offset
    
    def render(self) -> str:
        """Render the weekly table."""
        summary = self.tracker.get_weekly_summary(self.week_offset)
        today = datetime.now().date()
        week_start = today - timedelta(days=today.weekday()) + timedelta(weeks=self.week_offset)
        
        if not summary:
            return "[dim]No tasks recorded[/dim]"
        
        # Header with days
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        header = "Task".ljust(20)
        for i, day in enumerate(days):
            current_day = week_start + timedelta(days=i)
            header += f" | {day} ({current_day.strftime('%d-%m')})"
        
        lines = [header]
        lines.append("-" * len(header))
        
        # Add rows for each task
        for task_name in sorted(summary.keys()):
            task_data = summary[task_name]
            row = task_name[:19].ljust(20)
            
            for day_offset in range(7):
                current_day = week_start + timedelta(days=day_offset)
                seconds = task_data.get(current_day.isoformat(), 0)
                hours = seconds // 3600
                minutes = (seconds % 3600) // 60
                time_str = f"{int(hours)}h{int(minutes):02d}m"
                row += f" | {time_str:>10}"
            
            lines.append(row)
        
        # Add total row
        lines.append("-" * len(header))
        total_row = "TOTAL".ljust(20)
        for day_offset in range(7):
            current_day = week_start + timedelta(days=day_offset)
            total_seconds = sum(
                task_data.get(current_day.isoformat(), 0)
                for task_data in summary.values()
            )
            hours = total_seconds // 3600
            minutes = (total_seconds % 3600) // 60
            time_str = f"{int(hours)}h{int(minutes):02d}m"
            total_row += f" | {time_str:>10}"
        
        lines.append(total_row)
        
        return "\n".join(lines)


class DailyBreakdown(Static):
    """Display today's sessions."""
    
    def __init__(self, tracker: TimeTracker):
        super().__init__()
        self.tracker = tracker
    
    def render(self) -> str:
        """Render today's sessions."""
        sessions = self.tracker.get_todays_sessions()
        
        if not sessions:
            return "[dim]No sessions today[/dim]"
        
        lines = ["[bold]Today's Sessions:[/bold]"]
        
        for task_name, _, session in sessions:
            start_time = datetime.fromisoformat(session["start"]).strftime("%H:%M:%S")
            end_time = session["end"]
            
            if end_time:
                end_time = datetime.fromisoformat(end_time).strftime("%H:%M:%S")
                duration_sec = session["duration_seconds"]
                hours = duration_sec // 3600
                minutes = (duration_sec % 3600) // 60
                duration_str = f"{int(hours)}h {int(minutes)}m"
                lines.append(f"  {task_name}: {start_time} - {end_time} ({duration_str})")
            else:
                # Compute live duration since session start
                start_dt = datetime.fromisoformat(session["start"])
                now = datetime.now()
                delta = now - start_dt
                total_minutes = int(delta.total_seconds() // 60)
                hours = total_minutes // 60
                minutes = total_minutes % 60
                duration_str = f"{int(hours)}:{int(minutes):02d}"
                lines.append(f"  {task_name}: {start_time} - [bold green]ACTIVE ({duration_str})[/bold green]")
        
        return "\n".join(lines)


class TaskListModal(Screen):
    """Modal for selecting a task."""
    
    BINDINGS = [
        Binding("enter", "select", "Select", show=True),
        Binding("escape", "cancel", "Cancel", show=True),
    ]
    
    def __init__(self, tracker: TimeTracker, title: str, task_list: list, action_name: str):
        super().__init__()
        self.tracker = tracker
        self.title_text = title
        self.task_list = task_list
        self.action_name = action_name
        self.selected_task = None
    
    def compose(self) -> ComposeResult:
        yield Vertical(
            Label(self.title_text),
            ListView(
                *[ListItem(Label(task), id=f"task_{i}") for i, task in enumerate(self.task_list)],
                id="task_list",
            ),
            Label(f"[Enter] {self.action_name} | [Esc] Cancel"),
        )
    
    def on_mount(self):
        """Focus the list view and default-select the first item."""
        try:
            lv = self.query_one("#task_list", ListView)
            lv.focus()
            if lv.index is None and len(self.task_list) > 0:
                lv.index = 0
        except Exception:
            # Compose may not have run in some test contexts; ignore
            pass
    
    def action_select(self):
        """Handle task selection."""
        try:
            list_view = self.query_one("#task_list", ListView)
        except Exception:
            return None
        if list_view.index is None and len(self.task_list) > 0:
            list_view.index = 0
        if list_view.index is not None and 0 <= list_view.index < len(self.task_list):
            self.selected_task = self.task_list[list_view.index]
            # If running inside a real App, dismiss the screen; otherwise return the selection
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(self.selected_task)
            else:
                return self.selected_task

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Called when a list item is activated (Enter or click)."""
        # Prefer using the provided index when available
        idx = getattr(event, 'index', None)
        try:
            if idx is None:
                # Attempt to derive from the event item
                if event.item and event.item.id and event.item.id.startswith('task_'):
                    idx = int(event.item.id.split('_', 1)[1])
        except Exception:
            idx = None
        if idx is None:
            idx = 0
        if 0 <= idx < len(self.task_list):
            self.selected_task = self.task_list[idx]
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(self.selected_task)
            else:
                return self.selected_task
    
    def action_cancel(self):
        """Cancel the modal."""
        try:
            _ = self.app
        except Exception:
            _has_app = False
        else:
            _has_app = True

        if _has_app:
            self.dismiss(None)
        else:
            return None


class NewTaskModal(Screen):
    """Modal for adding a new task."""
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=True),
        Binding("enter", "add", "Add", show=True),
    ]

    
    def __init__(self, tracker: TimeTracker):
        super().__init__()
        self.tracker = tracker
    
    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("Enter task name:"),
            Input(id="task_input"),
            Horizontal(
                Button("Add", id="add_btn", variant="primary"),
                Button("Cancel", id="cancel_btn"),
            ),
        )
    
    def on_mount(self):
        # Ensure the input receives focus when the modal appears
        try:
            self.query_one("#task_input", Input).focus()
        except Exception:
            pass
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "add_btn":
            input_widget = self.query_one("#task_input", Input)
            task_name = input_widget.value.strip()
            self.result = task_name if task_name else None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(self.result)
            else:
                return self.result
        else:
            self.result = None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(None)
            else:
                return None

    def action_add(self):
        """Allow pressing Enter to submit the new task form."""
        try:
            input_widget = self.query_one("#task_input", Input)
            task_name = input_widget.value.strip()
            self.result = task_name if task_name else None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(self.result)
            else:
                return self.result
        except Exception:
            self.result = None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(None)
            else:
                return None

    def on_input_submitted(self, event: Input.Submitted):
        """Handle Enter key when inside the Input to submit the new task."""
        return self.action_add()

    def action_cancel(self):
        """Cancel the modal."""
        self.dismiss(None)


class TaskManagerModal(Screen):
    """Modal that lets user choose to Add or Delete tasks."""
    
    BINDINGS = [
        Binding("enter", "select", "Select", show=True),
        Binding("escape", "cancel", "Cancel", show=True),
    ]
    
    def __init__(self, tracker: TimeTracker):
        super().__init__()
        self.tracker = tracker
        self.options = ["Add Task", "Delete Task", "Cancel"]
        self.selection = None
    
    def compose(self) -> ComposeResult:
        yield Vertical(
            Label("Task Manager:"),
            ListView(*[ListItem(Label(opt), id=f"opt_{i}") for i, opt in enumerate(self.options)], id="manager_list"),
            Label("[Enter] Select | [Esc] Cancel"),
        )
    
    def on_mount(self):
        try:
            lv = self.query_one("#manager_list", ListView)
            lv.focus()
            if lv.index is None and len(self.options) > 0:
                lv.index = 0
        except Exception:
            # Compose may not have run in some test contexts; ignore
            pass
    
    def action_select(self):
        try:
            list_view = self.query_one("#manager_list", ListView)
        except Exception:
            # Compose hasn't run; nothing to select
            return None
        if list_view.index is None and len(self.options) > 0:
            list_view.index = 0
        if list_view.index is None:
            return None
        choice = self.options[list_view.index]
        if choice == "Add Task":
            self.selection = "ADD"
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss("ADD")
            else:
                return "ADD"
        elif choice == "Delete Task":
            self.selection = "DELETE"
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss("DELETE")
            else:
                return "DELETE"
        else:
            self.selection = None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(None)
            else:
                return None

    def action_cancel(self):
        """Cancel the manager modal."""
        try:
            _ = self.app
        except Exception:
            _has_app = False
        else:
            _has_app = True

        if _has_app:
            self.dismiss(None)
        else:
            return None

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Handle direct activation from the list (Enter or click)."""
        # Mirror action_select behavior
        return self.action_select()


class ManualAddModal(Screen):
    """Modal for manually adding a session."""
    
    BINDINGS = [
        Binding("escape", "cancel", "Cancel", show=True),
        Binding("enter", "add", "Add", show=True),
    ]
    
    def __init__(self, tracker: TimeTracker, preselected_task: str | None = None):
        super().__init__()
        self.tracker = tracker
        self.preselected_task = preselected_task
    
    def compose(self) -> ComposeResult:
        today = datetime.now().strftime("%d-%m-%Y")
        task_val = self.preselected_task if self.preselected_task else ""
        task_disabled = True if self.preselected_task else False
        yield Vertical(
            Label("Date (DD-MM-YYYY):"),
            Input(id="date_input", value=today),
            Label("Start (HH:MM):"),
            Input(id="start_input", value="09:00"),
            Label("Hours:"),
            Input(id="hours_input", value="0"),
            Label("Minutes:"),
            Input(id="minutes_input", value="0"),
            Label("Task name:"),
            Input(id="task_input", value=task_val, disabled=task_disabled),
            Horizontal(
                Button("Add", id="add_btn", variant="primary"),
                Button("Cancel", id="cancel_btn"),
            ),
        )
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button press."""
        if event.button.id == "add_btn":
            date_input = self.query_one("#date_input", Input).value.strip()
            start_input = self.query_one("#start_input", Input).value.strip()
            hours_input = self.query_one("#hours_input", Input).value.strip()
            minutes_input = self.query_one("#minutes_input", Input).value.strip()
            task_input = self.query_one("#task_input", Input).value.strip()
            
            try:
                hours = int(hours_input) if hours_input else 0
                minutes = int(minutes_input) if minutes_input else 0
                # Validate start_input format HH:MM
                if start_input:
                    parts = start_input.split(":")
                    if len(parts) != 2:
                        raise ValueError("Invalid start time")
                    h = int(parts[0]); m = int(parts[1])
                    if not (0 <= h < 24 and 0 <= m < 60):
                        raise ValueError("Invalid start time")
                else:
                    start_input = None

                if task_input and hours >= 0 and minutes >= 0:
                    self.dismiss((date_input, start_input, hours, minutes, task_input))
                else:
                    self.dismiss(None)
            except Exception:
                self.dismiss(None)
        else:
            self.dismiss(None)

    def action_add(self):
        """Allow pressing Enter to submit the manual add form."""
        try:
            date_input = self.query_one("#date_input", Input).value.strip()
            start_input = self.query_one("#start_input", Input).value.strip()
            hours_input = self.query_one("#hours_input", Input).value.strip()
            minutes_input = self.query_one("#minutes_input", Input).value.strip()
            task_input = self.query_one("#task_input", Input).value.strip()

            hours = int(hours_input) if hours_input else 0
            minutes = int(minutes_input) if minutes_input else 0

            # Validate and normalize start_input
            if start_input:
                parts = start_input.split(":")
                if len(parts) != 2:
                    raise ValueError("Invalid start time")
                sh, sm = int(parts[0]), int(parts[1])
                if not (0 <= sh < 24 and 0 <= sm < 60):
                    raise ValueError("Invalid start time")
                start_input_norm = f"{sh:02d}:{sm:02d}"
            else:
                start_input_norm = None

            self.result = (date_input, start_input_norm, hours, minutes, task_input) if (task_input and hours >= 0 and minutes >= 0) else None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                if self.result:
                    self.dismiss(self.result)
                else:
                    self.dismiss(None)
            else:
                return self.result
        except Exception:
            self.result = None
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(None)
            else:
                return None

    def on_input_submitted(self, event: Input.Submitted):
        """Handle Enter key when inside an Input to submit form."""
        return self.action_add()
    
    def action_cancel(self):
        """Cancel the modal."""
        self.dismiss(None)


class DeleteSessionModal(Screen):
    """Modal for deleting a session."""
    
    BINDINGS = [
        Binding("enter", "delete", "Delete", show=True),
        Binding("escape", "cancel", "Cancel", show=True),
    ]
    
    def __init__(self, tracker: TimeTracker):
        super().__init__()
        self.tracker = tracker
    
    def compose(self) -> ComposeResult:
        sessions = self.tracker.get_todays_sessions()
        
        if not sessions:
            yield Vertical(
                Label("No sessions to delete"),
                Button("OK", id="ok_btn", variant="primary"),
            )
            return
        
        session_items = []
        for idx, (task_name, _, session) in enumerate(sessions):
            start_time = datetime.fromisoformat(session["start"]).strftime("%H:%M:%S")
            end_time = session["end"]
            if end_time:
                end_time_str = datetime.fromisoformat(end_time).strftime("%H:%M:%S")
                session_text = f"{task_name} ({start_time} - {end_time_str})"
            else:
                session_text = f"{task_name} ({start_time} - ACTIVE)"
            session_items.append(ListItem(Label(session_text), id=f"session_{idx}"))
        
        yield Vertical(
            Label("Select session to delete:"),
            ListView(*session_items, id="session_list"),
            Label("[Enter] Delete | [Esc] Cancel"),
        )
    
    def on_mount(self):
        """Focus the list view and default-select first session."""
        try:
            lv = self.query_one("#session_list", ListView)
            lv.focus()
            sessions = self.tracker.get_todays_sessions()
            if lv.index is None and len(sessions) > 0:
                lv.index = 0
        except Exception:
            pass
    
    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle OK button."""
        self.dismiss(None)
    
    def action_delete(self):
        """Delete selected session."""
        try:
            list_view = self.query_one("#session_list", ListView)
        except Exception:
            return None
        sessions = self.tracker.get_todays_sessions()
        if list_view.index is None and len(sessions) > 0:
            list_view.index = 0
        if list_view.index is not None and 0 <= list_view.index < len(sessions):
            task_name, session_index, _ = sessions[list_view.index]
            self.tracker.delete_session(task_name, session_index)
            try:
                _ = self.app
            except Exception:
                _has_app = False
            else:
                _has_app = True

            if _has_app:
                self.dismiss(True)
            else:
                return True

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        """Delete when an item is activated via Enter or click."""
        return self.action_delete()
    
    def action_cancel(self):
        """Cancel the modal."""
        self.dismiss(None)


class TimeTrackerApp(Static):
    """Main time tracker widget."""
    
    # Keybindings are handled at the root App (TTApp) to avoid duplicate activations.
    
    def __init__(self, tracker: TimeTracker):
        super().__init__()
        self.tracker = tracker
        self.week_offset = 0
    
    def compose(self) -> ComposeResult:
        # Header is composed by the root App (TTApp) to remain persistent
        yield WeeklyTable(self.tracker, self.week_offset)
        yield DailyBreakdown(self.tracker)
    
    def on_mount(self):
        """Start auto-update timer."""
        self.set_interval(1.0, self.refresh_view)
    
    def refresh_view(self):
        """Refresh all display elements."""
        # Update weekly table
        weekly_table = self.query_one(WeeklyTable)
        weekly_table.week_offset = self.week_offset
        weekly_table.update()
        
        # Update daily breakdown
        daily_breakdown = self.query_one(DailyBreakdown)
        daily_breakdown.update()
    
    def action_new_task(self):
        """Open Task Manager (Add/Delete tasks). Prevent opening if the manager is already active."""
        try:
            current = None
            try:
                current = self.app.screen
            except Exception:
                current = None
            if isinstance(current, TaskManagerModal):
                return
        except Exception:
            # If any issues determining current screen, proceed normally
            pass

        def on_manager_dismiss(choice):
            if choice == "ADD":
                def on_new_dismiss(task_name):
                    if task_name:
                        self.tracker.add_task(task_name)
                    self.refresh_view()
                new_modal = NewTaskModal(self.tracker)
                self.app.push_screen(new_modal, on_new_dismiss)
            elif choice == "DELETE":
                tasks = self.tracker.get_tasks()
                if not tasks:
                    self.refresh_view()
                    return
                modal = TaskListModal(self.tracker, "Select task to delete:", tasks, "Delete")
                def on_delete_dismiss(task_name):
                    if task_name:
                        self.tracker.delete_task(task_name)
                    self.refresh_view()
                self.app.push_screen(modal, on_delete_dismiss)
            else:
                self.refresh_view()

        manager = TaskManagerModal(self.tracker)
        self.app.push_screen(manager, on_manager_dismiss)
    
    def action_start_stop(self):
        """Show start/stop modal."""
        # Prevent opening another start/stop selector if already active
        try:
            current = None
            try:
                current = self.app.screen
            except Exception:
                current = None
            if isinstance(current, TaskListModal):
                return
        except Exception:
            pass

        active_tasks = self.tracker.get_active_tasks()

        if active_tasks:
            # Show active tasks to stop
            modal = TaskListModal(
                self.tracker,
                "Select task to stop:",
                active_tasks,
                "Stop"
            )
        else:
            # Show available tasks to start
            tasks = self.tracker.get_tasks()
            if not tasks:
                return

            # Default to last used task if available
            last_used = self.tracker.get_last_used_task()
            if last_used and last_used in tasks:
                tasks_list = [last_used] + [t for t in tasks if t != last_used]
            else:
                tasks_list = tasks

            modal = TaskListModal(
                self.tracker,
                "Select task to start:",
                tasks_list,
                "Start"
            )
        
        def on_modal_dismiss(task_name):
            if task_name:
                if task_name in self.tracker.get_active_tasks():
                    self.tracker.stop_task(task_name)
                else:
                    self.tracker.start_task(task_name)
            self.refresh_view()
        
        self.app.push_screen(modal, on_modal_dismiss)
    
    def action_manual_add(self):
        """Show manual add flow: choose a task first, then open the manual add form prefilled."""
        tasks = self.tracker.get_tasks()
        if not tasks:
            # Nothing to add
            return

        def on_task_chosen(task_name):
            if not task_name:
                self.refresh_view()
                return
            def on_manual_dismiss(result):
                if result:
                    date_str, start_time, hours, minutes, task_name2 = result
                    self.tracker.add_manual_session(task_name2, date_str, hours, minutes, start_time)
                self.refresh_view()
            modal = ManualAddModal(self.tracker, preselected_task=task_name)
            self.app.push_screen(modal, on_manual_dismiss)

        selector = TaskListModal(self.tracker, "Select task for manual add:", tasks, "Select")
        self.app.push_screen(selector, on_task_chosen)
    
    def action_delete_session(self):
        """Show delete session modal (guard against duplicate modals)."""
        try:
            current = None
            try:
                current = self.app.screen
            except Exception:
                current = None
            if isinstance(current, DeleteSessionModal):
                return
        except Exception:
            pass

        def on_modal_dismiss(result):
            self.refresh_view()
        
        modal = DeleteSessionModal(self.tracker)
        self.app.push_screen(modal, on_modal_dismiss)
    
    def action_prev_week(self):
        """Navigate to previous week."""
        self.week_offset -= 1
        self.refresh_view()
    
    def action_next_week(self):
        """Navigate to next week. Cap at the current week (offset 0)."""
        if self.week_offset < 0:
            self.week_offset += 1
            self.refresh_view()

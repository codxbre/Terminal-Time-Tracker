"""Automated screenshot capture for proof-of-work."""

import subprocess
import threading
import random
import time
from datetime import datetime
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from config import get_screenshots_dir


class ScreenshotThread(threading.Thread):
    """Background thread for taking periodic screenshots."""
    
    def __init__(self, tracker):
        super().__init__(daemon=True)
        self.tracker = tracker
        self.running = False
        self.next_interval = self._random_interval()
    
    def _random_interval(self) -> float:
        """Get random interval between 4 and 8 minutes."""
        return random.uniform(240, 480)  # 4-8 minutes in seconds
    
    def run(self):
        """Main thread loop."""
        self.running = True
        last_screenshot = time.time()
        
        while self.running:
            time.sleep(1)  # Check every second
            
            # Only take screenshot if tasks are active
            if self.tracker.get_active_tasks():
                elapsed = time.time() - last_screenshot
                
                if elapsed >= self.next_interval:
                    self._take_screenshot()
                    last_screenshot = time.time()
                    self.next_interval = self._random_interval()
    
    def _take_screenshot(self):
        """Capture screenshot using grim (Wayland)."""
        try:
            now = datetime.now()
            date_dir = now.strftime("%d-%m-%Y")
            time_str = now.strftime("%H-%M-%S")
            
            screenshots_dir = get_screenshots_dir()
            target_dir = screenshots_dir / date_dir
            target_dir.mkdir(parents=True, exist_ok=True)
            
            screenshot_path = target_dir / f"screenshot_{time_str}.png"
            
            # Use grim for Wayland screenshot
            subprocess.run(
                ["grim", str(screenshot_path)],
                check=True,
                capture_output=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError):
            # grim not available or error occurred - silently fail
            pass
    
    def stop(self):
        """Stop the screenshot thread."""
        self.running = False

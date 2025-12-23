"""Configuration and API key validation."""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv


def validate_api_key():
    """Validate APP_API_KEY from .env file."""
    # Load .env from root directory
    env_path = Path(__file__).parent.parent / ".env"
    load_dotenv(env_path)
    
    api_key = os.getenv("APP_API_KEY")
    
    # Validate key exists and is exactly 16 characters
    if not api_key or len(api_key) != 16:
        print("Unauthorized Access")
        sys.exit(1)


def get_data_file():
    """Get path to work_data.json file."""
    return Path(__file__).parent.parent / "work_data.json"


def get_screenshots_dir():
    """Get path to screenshots directory."""
    return Path(__file__).parent.parent / "screenshots"

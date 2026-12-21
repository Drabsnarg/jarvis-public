from pathlib import Path
from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env")

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
DB_PATH = ROOT / "data" / "jarvis.db"
TEST_TRACKER_PATH = ROOT / "data" / "test_tracker.xlsx"
DEFAULT_PROJECT = "Jarvis"

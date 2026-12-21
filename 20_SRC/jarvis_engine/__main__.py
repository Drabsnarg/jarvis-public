"""python -B -m jarvis_engine status | pause | resume | doctor | core (see cli.py)."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())

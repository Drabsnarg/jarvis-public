"""Compatible GUI import of the shared engine project guard.

Both imports resolve to one module so existing test/open-handle hooks keep their identity.
"""
import sys
from jarvis_engine import project_guard
sys.modules[__name__]=project_guard

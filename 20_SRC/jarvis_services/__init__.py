"""Jarvis services (D22 Step 3; STEP3_DESIGN section 7): each runs as a separate process, started
only by the core's fixed launcher from a committed registry entry. Standard library only.
This package may use jarvis_gui's read-only collector; jarvis_engine never imports it."""

"""Jarvis engine core (D22 Step 2): the data-root guard, config and spend policy, lanes and data
classes, caps, the pause switch, the call log, the key store and the one provider-call wrapper.

Standard library only, except that stopping.py uses the vendored psutil (D176). Imports nothing from core, skills or jarvis_gui. Design:
10_DOCS/STEP2_DESIGN.md (revised 2026-10-19 for audit O1, O2, O5 and D25).
"""

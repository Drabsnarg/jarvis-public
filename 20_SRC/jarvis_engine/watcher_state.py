"""Read the bounded watcher summary through the guarded data-root boundary."""
import json
import os

from . import dataroot

MAX_SUMMARY_BYTES = 1024 * 1024


def summary(home, allowed_base=dataroot.ALLOWED_BASE, resolver=None, enabled=True):
    """Return the watcher's latest summary when that service is present, otherwise None."""
    if not home or not enabled:
        return None
    try:
        folder = os.path.join(dataroot.check(home, allowed_base, resolver), "watcher")
        if not os.path.isdir(folder):
            return None
        dataroot.check_entries(folder, ["latest.json"], allowed_base, resolver)
        with open(os.path.join(folder, "latest.json"), "rb") as stream:
            raw = stream.read(MAX_SUMMARY_BYTES + 1)
        if len(raw) > MAX_SUMMARY_BYTES:
            return None
        value = json.loads(raw.decode("utf-8"))
        return value if isinstance(value, dict) else None
    except (OSError, ValueError, dataroot.DataRootRefused):
        return None

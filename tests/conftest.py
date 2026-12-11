"""Pytest configuration ensuring deterministic offline mode during automated tests."""

import os

os.environ["OFFLINE_MODE"] = "true"

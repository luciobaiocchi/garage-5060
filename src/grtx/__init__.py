"""Installed entry point for the Garage 5060 terminal launcher."""
import os
from pathlib import Path
import sys


def main():
    # Keep the replay scripts and catalog in the same relative layout as a checkout.
    script = Path(__file__).parent / "scripts" / "grtx"
    os.execv(sys.executable, [sys.executable, str(script), *sys.argv[1:]])

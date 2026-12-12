#!/usr/bin/env python3
"""
PROJECT BLACKOUT - Desktop Receiver launcher.

Convenience entry point so the app can be started with a plain:

    python run_receiver.py

It ensures the repository root is importable (the package uses absolute
`desktop.src.*` imports) and then hands off to the real main().
Equivalent to:  python -m desktop.src.main
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from desktop.src.main import main

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Echo — say something you want to remember and get it back as a flashcard, one a day.

Run:  pip install -r requirements.txt   &&   python echo.py
The app itself lives in the echo_app package; this file is the entry point the installers build from.
"""

from echo_app.main import main

if __name__ == "__main__":
    main()

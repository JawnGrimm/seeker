"""One-click Windows entry point for the packaged SEEKER application."""
from __future__ import annotations

import os
import threading
import webbrowser

import uvicorn

from seeker_engine.web import app


def main() -> None:
    """Launch SEEKER locally and open its dashboard in the default browser."""
    port = int(os.environ.get("SEEKER_PORT", "8765"))
    url = f"http://127.0.0.1:{port}"
    if os.environ.get("SEEKER_NO_BROWSER") != "1":
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    print("Starting SEEKER. Keep this window open while using the app.")
    print(f"Dashboard: {url}")
    print("Your saved profile stays on this computer. Close this window to stop SEEKER.")
    uvicorn.run(app, host="127.0.0.1", port=port, reload=False)


if __name__ == "__main__":
    main()

"""NAV Initial Manifestation entrypoint.
Launches the headless FastAPI/Uvicorn server.
"""

from __future__ import annotations

import os

import uvicorn

from api.app import create_app

app = create_app()

if __name__ == "__main__":
    host = os.environ.get("NAV_HOST", "127.0.0.1")
    port = int(os.environ.get("NAV_PORT", "8000"))
    uvicorn.run("main:app", host=host, port=port, reload=False)

"""Enzonic / generic ASGI entry point for SAFI Business Manager.

Enzonic startup exports PORT=${SERVER_PORT} and runs `python3 -u main.py`.
All secrets are read from environment variables (or server-side .env), never committed.
"""

import os
import uvicorn


def main() -> None:
    port = int(os.getenv("PORT", os.getenv("SAFI_PORT", "8000")))
    print(f"[SAFI] Starting Business Manager on 0.0.0.0:{port}", flush=True)
    uvicorn.run(
        "api_server:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        workers=1,
        log_level="info",
    )


if __name__ == "__main__":
    main()

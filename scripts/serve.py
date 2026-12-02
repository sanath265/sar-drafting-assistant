"""Start the local web UI on http://127.0.0.1:8000 (loopback only)."""
import os

import _path  # noqa: F401
import uvicorn

if __name__ == "__main__":
    uvicorn.run("sar_assistant.web:app", host="127.0.0.1",
                port=int(os.getenv("SAR_PORT", "8000")), reload=False)

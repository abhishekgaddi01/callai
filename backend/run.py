import os
import sys
from pathlib import Path
import uvicorn

backend_dir = Path(__file__).resolve().parent
root_dir = backend_dir.parent

if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))
if str(backend_dir) not in sys.path:
    sys.path.insert(0, str(backend_dir))

if __name__ == "__main__":
    from backend.app.core.config import settings

    backend_dir = root_dir / "backend"
    is_dev = settings.APP_ENV.lower() != "production"
    uvicorn_kwargs = {
        "host": "0.0.0.0",
        "port": int(os.getenv("PORT", "8000")),
        "reload": is_dev,
    }
    if is_dev:
        uvicorn_kwargs["reload_dirs"] = [str(backend_dir)]
        uvicorn_kwargs["reload_excludes"] = [
            "*.db",
            "*.db-journal",
            "*.sqlite*",
            "storage/*",
            "__pycache__/*",
            "*.pyc",
        ]
    uvicorn.run("backend.app.main:app", **uvicorn_kwargs)

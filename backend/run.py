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
    backend_dir = root_dir / "backend"
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        reload_dirs=[str(backend_dir)],
        reload_excludes=[
            "*.db",
            "*.db-journal",
            "*.sqlite*",
            "storage/*",
            "__pycache__/*",
            "*.pyc"
        ]
    )

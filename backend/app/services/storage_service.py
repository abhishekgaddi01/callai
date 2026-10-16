import os
import uuid
import aiofiles
from pathlib import Path
from backend.app.core.config import settings

class StorageService:
    @staticmethod
    def ensure_storage_dir() -> Path:
        p = Path(settings.STORAGE_DIR)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @staticmethod
    async def save_audio_file(file_bytes: bytes, filename: str) -> str:
        """Saves audio file securely to disk and returns relative storage path."""
        base_dir = StorageService.ensure_storage_dir()
        ext = os.path.splitext(filename)[1] or ".wav"
        unique_name = f"{uuid.uuid4().hex}{ext}"
        target_path = base_dir / unique_name
        
        async with aiofiles.open(target_path, "wb") as f:
            await f.write(file_bytes)
            
        return str(target_path.as_posix())

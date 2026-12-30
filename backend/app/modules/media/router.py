from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.core.storage import resolve_local_avatar_path

router = APIRouter(prefix="/media", tags=["Media"])


@router.get("/avatars/{filename}")
def get_avatar(filename: str) -> FileResponse:
    path = resolve_local_avatar_path(filename)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=86400"})

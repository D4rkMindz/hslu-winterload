from fastapi import APIRouter

router = APIRouter()


@router.get("/healthz")
def healthz() -> dict[str, str]:
    """No external calls: it only says the process answers."""
    return {"status": "ok"}

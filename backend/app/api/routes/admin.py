from fastapi import APIRouter, Depends

from app.api.deps import get_current_user, get_document_service, get_user_repository, require_admin

router = APIRouter()


@router.get("/users")
def list_users(current_user=Depends(get_current_user), users=Depends(get_user_repository)) -> dict[str, object]:
    require_admin(current_user)
    return {"items": users.list()}


@router.get("/documents")
def admin_documents(current_user=Depends(get_current_user), document_service=Depends(get_document_service)) -> dict[str, object]:
    require_admin(current_user)
    return {"items": document_service.list_documents()}


@router.get("/usage")
def usage_metrics(current_user=Depends(get_current_user)) -> dict[str, object]:
    require_admin(current_user)
    return {"items": []}


@router.get("/logs")
def logs(current_user=Depends(get_current_user)) -> dict[str, object]:
    require_admin(current_user)
    return {"items": []}

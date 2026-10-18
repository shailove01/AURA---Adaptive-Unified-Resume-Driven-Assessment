from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.admin.service import get_admin_dashboard
from app.auth.dependencies import require_admin
from app.core.database import get_db
from app.models.user import User
from app.schemas.admin import AdminDashboardResponse


router = APIRouter(
    prefix="/admin",
    tags=["Administration"])


@router.get("/dashboard",
    response_model=AdminDashboardResponse)
def get_admin_dashboard_endpoint(
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin)):
    return get_admin_dashboard(db=db)
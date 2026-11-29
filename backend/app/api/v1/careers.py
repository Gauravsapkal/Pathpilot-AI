import math

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.career import (
    CareerDetailResponse,
    CareersListResponse,
    PaginatedMetaInfo,
)
from app.schemas.health import MetaInfo
from app.services import career_service

router = APIRouter(prefix="/careers", tags=["careers"])


def _req_id(request: Request) -> str:
    return getattr(request.state, "request_id", "-")


@router.get("", response_model=CareersListResponse, status_code=status.HTTP_200_OK)
def list_careers(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    category: str | None = Query(default=None, max_length=50),
    page: int = Query(default=1, ge=1, le=100),
    page_size: int = Query(default=20, ge=1, le=50),
    db: Session = Depends(get_db),
) -> CareersListResponse:
    """List curated careers with search, category filter, and pagination."""
    careers, total_items = career_service.list_careers(
        db=db, q=q, category=category, page=page, page_size=page_size
    )
    total_pages = max(1, math.ceil(total_items / page_size))
    return CareersListResponse(
        data=[career_service.to_career_summary(c) for c in careers],
        meta=PaginatedMetaInfo(
            request_id=_req_id(request),
            page=page,
            page_size=page_size,
            total_items=total_items,
            total_pages=total_pages,
        ),
    )


@router.get("/{career_id}", response_model=CareerDetailResponse, status_code=status.HTTP_200_OK)
def get_career(
    career_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> CareerDetailResponse:
    """Retrieve complete career details by UUID or slug."""
    detail = career_service.get_career_detail(db, career_id)
    return CareerDetailResponse(
        data=detail,
        meta=MetaInfo(request_id=_req_id(request)),
    )

import hashlib
import ipaddress
import re
import socket
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth.dependencies import require_admin
from app.core.database import get_db
from app.models.company_pattern import CompanyPattern, CompanyPatternVersion
from app.models.user import User
from app.schemas.company_pattern import (
    CompanyPatternCreate,
    CompanyPatternResponse,
    CompanyPatternUpdate,
    CompanyPatternVersionResponse,
)


router = APIRouter(tags=["Company practice patterns"])


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


def _source_fingerprint(source_url: str) -> str:
    parsed = urlsplit(source_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise HTTPException(status_code=422, detail="Official sources must use HTTPS.")

    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "localhost.localdomain"} or host.endswith((".local", ".internal")):
        raise HTTPException(status_code=422, detail="This source host is not allowed.")

    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise HTTPException(status_code=502, detail="Could not resolve the official source.") from exc
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise HTTPException(status_code=422, detail="This source host is not publicly reachable.")

    request = Request(source_url, headers={"User-Agent": "AURA-Company-Pattern-Checker/1.0", "Accept": "text/html,text/plain"})
    opener = build_opener(_NoRedirect)
    try:
        with opener.open(request, timeout=12) as response:
            if response.status != 200:
                raise HTTPException(status_code=502, detail=f"Source returned HTTP {response.status}.")
            body = response.read(1_000_001)
    except HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Source returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError, OSError) as exc:
        raise HTTPException(status_code=502, detail="Could not read the official source.") from exc

    if len(body) > 1_000_000:
        raise HTTPException(status_code=413, detail="Official source is larger than 1 MB.")
    text = body.decode("utf-8", errors="replace")
    text = re.sub(r"(?is)<(script|style|noscript)\b.*?</\1\s*>", " ", text)
    text = re.sub(r"(?s)<[^>]*>", " ", text)
    text = re.sub(r"\s+", " ", text).strip().casefold()
    if not text:
        raise HTTPException(status_code=422, detail="Official source did not contain readable text.")
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _view(pattern: CompanyPattern, *, published: bool = False) -> dict:
    sections = pattern.published_sections if published else pattern.draft_sections
    return {
        "id": str(pattern.id),
        "company_name": pattern.company_name,
        "role_family": pattern.role_family,
        "official_source_url": pattern.official_source_url,
        "sections": sections or [],
        "version": pattern.version,
        "status": pattern.status,
        "checked_at": pattern.checked_at,
        "source_changed": pattern.pending_source_fingerprint is not None,
    }


def refresh_pattern_source(pattern: CompanyPattern) -> bool:
    fingerprint = _source_fingerprint(pattern.official_source_url)
    changed = pattern.source_fingerprint is not None and fingerprint != pattern.source_fingerprint
    pattern.checked_at = datetime.now(timezone.utc)
    if changed:
        pattern.pending_source_fingerprint = fingerprint
        pattern.status = "REVIEW_REQUIRED"
    elif pattern.source_fingerprint is None:
        pattern.source_fingerprint = fingerprint
    return changed


@router.get("/company-patterns", response_model=list[CompanyPatternResponse])
def list_published_company_patterns(db: Session = Depends(get_db)):
    patterns = (
        db.query(CompanyPattern)
        .filter(CompanyPattern.published_sections.isnot(None))
        .order_by(CompanyPattern.company_name, CompanyPattern.role_family)
        .all()
    )
    return [_view(pattern, published=True) for pattern in patterns]


@router.get("/admin/company-patterns", response_model=list[CompanyPatternResponse])
def list_company_patterns_for_admin(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    patterns = db.query(CompanyPattern).order_by(CompanyPattern.company_name, CompanyPattern.role_family).all()
    return [_view(pattern) for pattern in patterns]


@router.post("/admin/company-patterns", response_model=CompanyPatternResponse, status_code=status.HTTP_201_CREATED)
def create_company_pattern(
    payload: CompanyPatternCreate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pattern = CompanyPattern(
        company_name=payload.company_name.strip(),
        role_family=payload.role_family.strip(),
        official_source_url=str(payload.official_source_url),
        draft_sections=[section.model_dump(mode="json") for section in payload.sections],
    )
    db.add(pattern)
    db.commit()
    db.refresh(pattern)
    return _view(pattern)


@router.patch("/admin/company-patterns/{pattern_id}", response_model=CompanyPatternResponse)
def update_company_pattern_draft(
    pattern_id: UUID,
    payload: CompanyPatternUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pattern = db.get(CompanyPattern, pattern_id)
    if pattern is None:
        raise HTTPException(status_code=404, detail="Company pattern not found.")

    changes = payload.model_dump(exclude_unset=True)
    if "company_name" in changes:
        pattern.company_name = changes["company_name"].strip()
    if "role_family" in changes:
        pattern.role_family = changes["role_family"].strip()
    if "official_source_url" in changes and changes["official_source_url"] is not None:
        pattern.official_source_url = str(changes["official_source_url"])
        pattern.source_fingerprint = None
        pattern.pending_source_fingerprint = None
        pattern.checked_at = None
    if "sections" in changes and changes["sections"] is not None:
        pattern.draft_sections = [section.model_dump(mode="json") for section in payload.sections]
    pattern.status = "DRAFT" if pattern.published_sections is None else "REVIEW_REQUIRED"
    db.commit()
    db.refresh(pattern)
    return _view(pattern)


@router.post("/admin/company-patterns/{pattern_id}/check-source", response_model=CompanyPatternResponse)
def check_company_pattern_source(
    pattern_id: UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pattern = db.get(CompanyPattern, pattern_id)
    if pattern is None:
        raise HTTPException(status_code=404, detail="Company pattern not found.")
    refresh_pattern_source(pattern)
    db.commit()
    db.refresh(pattern)
    return _view(pattern)


@router.post("/admin/company-patterns/{pattern_id}/publish", response_model=CompanyPatternResponse)
def publish_company_pattern(
    pattern_id: UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    pattern = db.get(CompanyPattern, pattern_id)
    if pattern is None:
        raise HTTPException(status_code=404, detail="Company pattern not found.")
    if not pattern.draft_sections:
        raise HTTPException(status_code=409, detail="Add a draft section plan before publishing.")

    version = pattern.version + 1
    source_fingerprint = pattern.pending_source_fingerprint or pattern.source_fingerprint
    pattern.published_sections = pattern.draft_sections
    pattern.version = version
    pattern.status = "PUBLISHED"
    pattern.source_fingerprint = source_fingerprint
    pattern.pending_source_fingerprint = None
    db.add(CompanyPatternVersion(
        company_pattern_id=pattern.id,
        version=version,
        sections=pattern.published_sections,
        source_fingerprint=source_fingerprint,
        reviewed_by_user_id=admin.id,
    ))
    db.commit()
    db.refresh(pattern)
    return _view(pattern, published=True)


@router.get("/admin/company-patterns/{pattern_id}/versions", response_model=list[CompanyPatternVersionResponse])
def list_company_pattern_versions(
    pattern_id: UUID,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if db.get(CompanyPattern, pattern_id) is None:
        raise HTTPException(status_code=404, detail="Company pattern not found.")
    versions = (
        db.query(CompanyPatternVersion)
        .filter(CompanyPatternVersion.company_pattern_id == pattern_id)
        .order_by(CompanyPatternVersion.version.desc())
        .all()
    )
    return versions

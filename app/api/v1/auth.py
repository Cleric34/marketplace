"""Authentication endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

from app.config import get_settings
from app.core.audit import write_audit
from app.core.deps import CurrentUser, get_current_user
from app.core.responses import ok
from app.core.security import create_access_token, hash_password, verify_password
from app.database import get_db
from app.models import Role, User, UserRole
from app.schemas.auth import LoginIn, RegisterIn, UserOut
from app.schemas.common import TokenOut

router = APIRouter(prefix="/auth", tags=["Auth"])
settings = get_settings()


def _roles_for(user: User) -> list[str]:
    return [ur.role.name for ur in user.roles if ur.role]


@router.post("/register", response_model=dict)
def register(payload: RegisterIn, request: Request, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        # Generic message — avoid user enumeration detail
        raise HTTPException(status_code=400, detail="Unable to register with provided credentials")

    role = db.query(Role).filter(Role.name == payload.role).first()
    if not role:
        raise HTTPException(status_code=400, detail="Invalid role")

    user = User(
        email=payload.email.lower(),
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        phone=payload.phone.strip(),
        company_name=payload.company_name.strip(),
    )
    if payload.role == "vendor":
        user.vendor_code = f"VND-{payload.email.split('@')[0][:8].upper()}"
        user.vendor_tier = "standard"

    db.add(user)
    db.flush()
    db.add(UserRole(user_id=user.id, role_id=role.id))
    write_audit(
        db,
        actor_id=user.id,
        action="auth.register",
        resource_type="user",
        resource_id=str(user.id),
        after={"email": user.email, "role": payload.role},
        ip_address=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", ""),
    )
    db.commit()
    return ok({"id": user.id, "email": user.email, "role": payload.role}, message="registered")


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .options(joinedload(User.roles).joinedload(UserRole.role))
        .filter(User.email == payload.email.lower())
        .first()
    )
    # Constant-ish failure path
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        write_audit(
            db,
            actor_id=user.id if user else None,
            action="auth.login_failed",
            resource_type="user",
            resource_id=str(user.id) if user else payload.email.lower(),
            ip_address=request.client.host if request.client else "",
            user_agent=request.headers.get("user-agent", ""),
            commit=True,
        )
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    roles = _roles_for(user)
    token = create_access_token(
        str(user.id),
        extra_claims={"roles": roles, "email": user.email},
    )
    write_audit(
        db,
        actor_id=user.id,
        action="auth.login",
        resource_type="user",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", ""),
        commit=True,
    )
    return TokenOut(
        access_token=token,
        expires_in=settings.access_token_expire_minutes * 60,
        roles=roles,
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
    )


@router.get("/me", response_model=dict)
def me(current: Annotated[CurrentUser, Depends(get_current_user)]):
    u = current.user
    return ok(
        UserOut(
            id=u.id,
            email=u.email,
            full_name=u.full_name,
            phone=u.phone,
            company_name=u.company_name,
            is_active=u.is_active,
            roles=current.roles,
            vendor_code=u.vendor_code,
            avg_rating=u.avg_rating,
        ).model_dump()
    )
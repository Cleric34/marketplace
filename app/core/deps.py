"""FastAPI dependencies for authentication and authorization."""

from __future__ import annotations

from typing import Annotated, Optional

from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.rbac import ROLE_PERMISSIONS
from app.core.security import safe_token_payload
from app.database import get_db
from app.models import Role, User, UserRole

bearer_scheme = HTTPBearer(auto_error=False)


class CurrentUser:
    def __init__(self, user: User, roles: list[str], permissions: set[str]):
        self.user = user
        self.roles = roles
        self.permissions = permissions

    @property
    def id(self) -> int:
        return self.user.id

    @property
    def email(self) -> str:
        return self.user.email

    def has_permission(self, code: str) -> bool:
        return code in self.permissions

    def has_any_role(self, *names: str) -> bool:
        return any(r in self.roles for r in names)


def _load_user_auth(db: Session, user_id: int) -> CurrentUser:
    user = (
        db.query(User)
        .options(joinedload(User.roles).joinedload(UserRole.role))
        .filter(User.id == user_id, User.is_active.is_(True))
        .first()
    )
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or missing user")

    roles = [ur.role.name for ur in user.roles if ur.role]
    permissions: set[str] = set()
    for role in roles:
        permissions.update(ROLE_PERMISSIONS.get(role, []))
    return CurrentUser(user=user, roles=roles, permissions=permissions)


def get_current_user(
    request: Request,
    db: Annotated[Session, Depends(get_db)],
    credentials: Annotated[Optional[HTTPAuthorizationCredentials], Depends(bearer_scheme)] = None,
    x_access_token: Annotated[Optional[str], Header(alias="X-Access-Token")] = None,
) -> CurrentUser:
    token = None
    if credentials and credentials.credentials:
        token = credentials.credentials
    elif x_access_token:
        token = x_access_token

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = safe_token_payload(token)
    if not payload or "sub" not in payload:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")

    try:
        user_id = int(payload["sub"])
    except (TypeError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    current = _load_user_auth(db, user_id)
    # Attach for audit middleware convenience
    request.state.current_user = current
    return current


def require_permissions(*codes: str):
    def checker(current: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        missing = [c for c in codes if not current.has_permission(c)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing permissions: {', '.join(missing)}",
            )
        return current

    return checker


def require_roles(*role_names: str):
    def checker(current: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if not current.has_any_role(*role_names) and not current.has_any_role("super_admin", "admin"):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role")
        return current

    return checker
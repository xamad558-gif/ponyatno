"""``/api/v1/admin``: only an administrator gets past ``require_roles("admin")``."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from ..core.auth import require_roles
from ..core.db import get_session
from ..core.models import UserAccount
from . import service
from .schemas import AccountList, AdminAccount, CreateAccount, NewPassword, Overview, Role

admin = APIRouter(prefix="/api/v1/admin", tags=["admin"])
only_admin = require_roles("admin")


@admin.get("/overview", response_model=Overview)
def overview(_: UserAccount = Depends(only_admin), session: Session = Depends(get_session)) -> Overview:
    return service.overview(session)


@admin.get("/accounts", response_model=AccountList)
def accounts(
    role: Role | None = None,
    q: str | None = Query(default=None, max_length=120),
    active: bool | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    _: UserAccount = Depends(only_admin),
    session: Session = Depends(get_session),
) -> AccountList:
    total, rows = service.list_accounts(session, role=role, q=q, active=active, limit=limit, offset=offset)
    return AccountList(total=total, items=[AdminAccount.model_validate(r) for r in rows])


@admin.post("/accounts", response_model=AdminAccount, status_code=status.HTTP_201_CREATED)
def create(data: CreateAccount, me: UserAccount = Depends(only_admin), session: Session = Depends(get_session)):
    row = service.create_account(session, me, data)
    session.commit()
    return AdminAccount.model_validate(row)


@admin.post("/accounts/{account_id}/deactivate", response_model=AdminAccount)
def deactivate(account_id: int, me: UserAccount = Depends(only_admin), session: Session = Depends(get_session)):
    row = service.set_active(session, me, account_id, False)
    session.commit()
    return AdminAccount.model_validate(row)


@admin.post("/accounts/{account_id}/activate", response_model=AdminAccount)
def activate(account_id: int, me: UserAccount = Depends(only_admin), session: Session = Depends(get_session)):
    row = service.set_active(session, me, account_id, True)
    session.commit()
    return AdminAccount.model_validate(row)


@admin.post("/accounts/{account_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def password(
    account_id: int, data: NewPassword, me: UserAccount = Depends(only_admin), session: Session = Depends(get_session)
) -> Response:
    service.set_password(session, me, account_id, data.password)
    session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

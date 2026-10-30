"""Request-scoped dependencies: settings, principal and unit-of-work sessions."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import authenticate
from genesis_x_core.storage.db import session_scope
from genesis_x_governance.permissions import Principal, require


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_principal(request: Request) -> Principal:
    principal = authenticate(request, request.app.state.settings)
    request.state.principal = principal.name
    return principal


def requires(action: str) -> Callable[[Principal], Principal]:
    def dependency(principal: Annotated[Principal, Depends(get_principal)]) -> Principal:
        require(principal, action)
        return principal

    return dependency


class UnitOfWork:
    """``with uow() as session`` commits on success and rolls back on error."""

    def __init__(self, request: Request):
        self.factory = request.app.state.session_factory

    @contextmanager
    def __call__(self) -> Iterator[Session]:
        with session_scope(self.factory) as session:
            yield session


SettingsDep = Annotated[Settings, Depends(get_settings)]
PrincipalDep = Annotated[Principal, Depends(get_principal)]
UowDep = Annotated[UnitOfWork, Depends(UnitOfWork)]

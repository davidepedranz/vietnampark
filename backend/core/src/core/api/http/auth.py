import secrets
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime

from fastapi import Header, HTTPException, status
from structlog.contextvars import bind_contextvars

from core.api.dependencies import ApiDependencies
from core.shared.models.user import User


def make_require_user(dependencies: ApiDependencies) -> Callable[[str | None], Awaitable[User]]:
    """
    Build a FastAPI dependency that resolves the bearer token to a `User` or raises 401.
    """

    async def require_user(authorization: str | None = Header(default=None)) -> User:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="missing bearer token",
            )

        token = authorization.split(None, 1)[1].strip()

        user = await dependencies.repository.get_user_for_valid_token(token, datetime.now(UTC))
        if user is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid session")

        bind_contextvars(username=user.username)

        return user

    return require_user


def make_require_admin(dependencies: ApiDependencies) -> Callable[[str | None], Awaitable[User]]:
    """
    Build a FastAPI dependency that requires a logged-in user with the `admin` username.
    """
    require_user = make_require_user(dependencies)

    async def require_admin(authorization: str | None = Header(default=None)) -> User:
        user = await require_user(authorization)

        if user.username != "admin":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="admin only")

        return user

    return require_admin


def make_require_api_key(dependencies: ApiDependencies) -> Callable[[str | None], Awaitable[None]]:
    """
    Build a FastAPI dependency that compares the `X-API-Key` header to the configured key.
    """
    expected = dependencies.settings.gate_api_key

    async def require_api_key(
        x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    ) -> None:
        if not x_api_key or not secrets.compare_digest(x_api_key, expected):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid api key")

    return require_api_key

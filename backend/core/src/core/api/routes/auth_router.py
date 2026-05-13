import logging
import secrets
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Header, status
from fastapi.responses import Response

from core.api.dependencies import ApiDependencies
from core.shared.immutable_model import ImmutableModel
from core.shared.models.session import Session

_LOGGER = logging.getLogger(__name__)


class LoginRequest(ImmutableModel):
    username: str


class LoginResponse(ImmutableModel):
    token: str
    expires_at: datetime


def create_auth_router(dependencies: ApiDependencies) -> APIRouter:
    """
    Build the router that handles login and logout.

    First sight of a username auto-creates the user; every successful login mints a fresh
    bearer session token whose lifetime comes from settings.
    """
    router = APIRouter(tags=["auth"])

    @router.post("/auth/login")
    async def login(body: LoginRequest) -> LoginResponse:
        username = body.username.strip().lower()

        user = await dependencies.repository.get_user_by_username(username)
        if user is None:
            user = await dependencies.repository.create_user(username)
            _LOGGER.info("created user %s (id=%s)", user.username, user.id)

        token = secrets.token_urlsafe(32)

        now = datetime.now(UTC)
        expires_at = now + timedelta(minutes=dependencies.settings.session_lifetime_minutes)

        session = Session(token=token, user_id=user.id, created_at=now, expires_at=expires_at)
        await dependencies.repository.create_session(session)

        _LOGGER.info("login for user %s (id=%s)", user.username, user.id)

        return LoginResponse(token=token, expires_at=expires_at)

    @router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
    async def logout(authorization: str | None = Header(default=None)) -> Response:
        if authorization and authorization.lower().startswith("bearer "):
            token = authorization.split(None, 1)[1].strip()
            await dependencies.repository.delete_session(token)

        _LOGGER.info("logout")

        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router

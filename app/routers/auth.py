from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from opentelemetry import trace
from sqlalchemy import select

from app.auth import create_access_token, hash_password, role_checker, verify_password
from app.database import DatabaseSession
from app.models import User
from app.observability import logger
from app.schemas import Token

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
tracer = trace.get_tracer(__name__)


@router.post("/login", response_model=Token, responses={401: {"description": "Incorrect username or password"}})
async def login(form_data: Annotated[OAuth2PasswordRequestForm, Depends()], db: DatabaseSession):
    with tracer.start_as_current_span("auth.login") as span:
        span.set_attribute("user.username", form_data.username)

        result = await db.execute(select(User).where(User.username == form_data.username))
        user = result.scalar_one_or_none()
        if not user or not verify_password(form_data.password, user.hashed_password):
            logger.warning("auth_failed_invalid_credentials", username=form_data.username)
            span.set_status(trace.StatusCode.ERROR, "Invalid credentials")
            raise HTTPException(status_code=401, detail="Incorrect username or password")

        token = create_access_token(data={"sub": user.username, "role": user.role})

        # Attach observability context
        span.set_attribute("user.role", str(user.role))
        logger.info("auth_login_success", username=user.username, role=str(user.role))

        return Token(access_token=token, token_type="bearer")

import hashlib

from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .models import User


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db)
):
    if not authorization:
        raise HTTPException(
            status_code=401,
            detail="Authorization header is missing"
        )

    parts = authorization.split()

    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Invalid authorization format. Use Bearer token."
        )

    token = parts[1]

    token_hash = hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()

    user = db.query(User).filter(
        User.token_hash == token_hash
    ).first()

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or unknown bearer token"
        )

    return user
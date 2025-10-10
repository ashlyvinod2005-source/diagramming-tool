# auth_service.py
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session
from dotenv import load_dotenv
from database import get_db
from models.models import User

load_dotenv()

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY is not set in the .env file")

ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = 30  # Token expires after 30 minutes

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# OAuth2 scheme with full token URL for prefixed router (/auth/token)
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token")

# Utility functions
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain password against a hashed password."""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hash a plain password, truncating to 72 bytes if necessary (bcrypt limit)."""
    if not password:
        raise ValueError("Password cannot be empty")
    # Encode to bytes for accurate length check (handles UTF-8 multibyte chars)
    password_bytes = password.encode('utf-8')
    if len(password_bytes) > 72:
        print(f"Warning: Password truncated to 72 bytes for bcrypt compatibility")  # Optional log
        password_bytes = password_bytes[:72]
        password = password_bytes.decode('utf-8', errors='ignore')  # Ignore decode errors
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(timezone.utc) + expires_delta
    else:
        expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(
    token: str = Depends(oauth2_scheme),  # For HTTP: auto-extract from header
    db: Session = Depends(get_db)  # For HTTP: auto-injected
) -> User:
    """
    Get the current user from a JWT token.
    - For HTTP routes: Uses Depends for token/DB.
    - For WebSocket: Call manually with explicit token and db (e.g., get_current_user_manual(token, db)).
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    user = db.query(User).filter(User.username == username).first()
    if user is None:
        raise credentials_exception
    return user

# Helper for manual call (e.g., in WebSocket)
def get_current_user_manual(token: str, db: Session) -> Optional[User]:
    """
    Manual version for non-HTTP contexts (e.g., WebSocket).
    Returns User or None if invalid.
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        if username is None:
            return None
    except JWTError:
        return None
    user = db.query(User).filter(User.username == username).first()
    return user

def get_user_by_username(db: Session, username: str):
    """Retrieve a user by username."""
    return db.query(User).filter(User.username == username).first()
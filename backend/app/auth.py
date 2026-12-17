import base64, hashlib, hmac, os, re, secrets
from datetime import datetime, timedelta, timezone
import jwt
from fastapi import HTTPException, Depends
from fastapi.security import OAuth2PasswordBearer
from .db import db
SECRET=os.getenv("JWT_SECRET") or secrets.token_urlsafe(48)
if SECRET=="replace-with-a-long-random-secret":
    SECRET=secrets.token_urlsafe(48)
oauth=OAuth2PasswordBearer(tokenUrl="/api/auth/login")
def hash_password(password):
    salt=os.urandom(16)
    key=hashlib.pbkdf2_hmac("sha256",password.encode(),salt,600000)
    return base64.b64encode(salt+key).decode()
def verify(password,stored):
    raw=base64.b64decode(stored)
    return hmac.compare_digest(raw[16:],hashlib.pbkdf2_hmac("sha256",password.encode(),raw[:16],600000))
def token(uid):
    return jwt.encode({"sub":uid,"exp":datetime.now(timezone.utc)+timedelta(hours=12)},SECRET,algorithm="HS256")
def current_user(value=Depends(oauth)):
    try: uid=jwt.decode(value,SECRET,algorithms=["HS256"])["sub"]
    except (jwt.PyJWTError,KeyError):raise HTTPException(401,"Please sign in again")
    with db() as s: user=s.one("SELECT id,name,email,created_at FROM users WHERE id=?",(uid,))
    if not user:raise HTTPException(401,"Account not found")
    return user

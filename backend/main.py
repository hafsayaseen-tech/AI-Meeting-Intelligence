import os
import jwt
from datetime import datetime, timedelta, timezone
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from database import get_db_connection
from pwdlib import PasswordHash
from psycopg2.errors import UniqueViolation
from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.middleware.cors import CORSMiddleware
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
password_hasher = PasswordHash.recommended()
SECRET_KEY = os.environ["JWT_SECRET"]
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30
def create_access_token(user_id):
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expire
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
security = HTTPBearer()


def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        payload = jwt.decode(
            credentials.credentials,
            SECRET_KEY,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]}
        )
        return int(payload["sub"])

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

class UserRegister(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserLogin(BaseModel):
    email: str
    password: str


@app.get("/")
def home():
    return {"message": "AI Meeting Intelligence Backend is running"}


@app.post("/register", status_code=201)
def register(user: UserRegister):
    hashed_password = password_hasher.hash(user.password)
    conn = get_db_connection()

    try:
        with conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO users (name, email, password_hash)
                    VALUES (%s, %s, %s)
                    """,
                    (user.name, user.email.strip().lower(), hashed_password)
                )

        return {"message": "Account created successfully"}

    except UniqueViolation:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    finally:
        conn.close()


@app.post("/login")
def login(user: UserLogin):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT user_id, name, password_hash
                FROM users WHERE email = %s
                """,
                (user.email.strip().lower(),)
            )
            result = cursor.fetchone()

        if not result or not password_hasher.verify(
            user.password, result[2]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )
        return {
            "message": "Login successful",
            "user_id": result[0],
            "name": result[1],
            "access_token": create_access_token(result[0]),
            "token_type": "bearer"
        }

    finally:
        conn.close()

@app.get("/profile")
def profile(user_id: int = Depends(verify_token)):
    conn = get_db_connection()

    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT user_id, name, email FROM users WHERE user_id = %s",
                (user_id,)
            )
            user = cursor.fetchone()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User not found"
            )

        return {
            "user_id": user[0],
            "name": user[1],
            "email": user[2]
        }

    finally:
        conn.close()
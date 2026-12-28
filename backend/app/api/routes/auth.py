from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from app.core.security import create_access_token, hash_password, verify_password
from app.db.mongodb import get_db
from app.models.user import user_document, user_to_out
from app.schemas.user import Token, UserCreate, UserLogin

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=Token, status_code=status.HTTP_201_CREATED)
async def signup(payload: UserCreate):
    db = get_db()
    doc = user_document(
        name=payload.name,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        age=payload.age,
        monthly_income=payload.monthly_income,
        risk_appetite=payload.risk_appetite or "moderate",
    )
    try:
        result = await db.users.insert_one(doc)
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="An account with this email already exists.")

    doc["_id"] = result.inserted_id
    access_token = create_access_token({"sub": str(result.inserted_id)})
    return Token(access_token=access_token, user=user_to_out(doc))


@router.post("/login", response_model=Token)
async def login(form_data: OAuth2PasswordRequestForm = Depends()):
    db = get_db()
    user = await db.users.find_one({"email": form_data.username.lower()})
    if not user or not verify_password(form_data.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    access_token = create_access_token({"sub": str(user["_id"])})
    return Token(access_token=access_token, user=user_to_out(user))


@router.post("/login-json", response_model=Token)
async def login_json(payload: UserLogin):
    """JSON-friendly login alternative for the React frontend (avoids form-encoding)."""
    db = get_db()
    user = await db.users.find_one({"email": payload.email.lower()})
    if not user or not verify_password(payload.password, user["hashed_password"]):
        raise HTTPException(status_code=401, detail="Incorrect email or password.")

    access_token = create_access_token({"sub": str(user["_id"])})
    return Token(access_token=access_token, user=user_to_out(user))

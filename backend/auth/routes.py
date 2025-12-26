from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.auth import schemas
from backend.auth.models import User
from backend.auth.utils import (
    hash_password,
    create_access_token,
    authenticate_user,
    get_current_user,
)

router = APIRouter()



@router.post("/signup", response_model=schemas.UserOut, status_code=201)
def signup(payload: schemas.SignupIn, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        clazz=payload.clazz,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@router.post("/login", response_model=schemas.LoginOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    # OAuth2PasswordRequestForm expects "username" (email) and "password"
    user = authenticate_user(db, form.username, form.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect email or password")
    token = create_access_token({"sub": user.email})
    return schemas.LoginOut(access_token=token)

@router.get("/me", response_model=schemas.UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.patch("/me/class", response_model=schemas.UserOut)
def update_class(
    data: schemas.UpdateClassIn,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    current_user.clazz = data.clazz
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return current_user
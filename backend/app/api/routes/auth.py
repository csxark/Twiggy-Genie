import secrets
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models import Cart, User, UserProfile
from app.repositories.users import find_user_by_email
from app.schemas import EvalTokenIn, LoginIn, ProfileOut, ProfilePatch, SignupIn, TokenOut

router = APIRouter(tags=["authentication"])


def output_profile(user: User) -> dict:
    p = user.profile
    return {"user_id": user.id, "email": user.email, "name": p.name, "delivery_address": p.delivery_address, "delivery_lat": p.delivery_lat, "delivery_lng": p.delivery_lng, "diet": p.diet, "allergens": p.allergens or [], "default_budget": p.default_budget, "city": p.city}


@router.post("/auth/signup", status_code=201)
def signup(payload: SignupIn, db: Session = Depends(get_db)):
    user = User(email=payload.email.lower(), password_hash=hash_password(payload.password), profile=UserProfile(name=payload.name, city=payload.city, diet="nonveg", allergens=[]))
    user.cart = Cart()
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, detail={"code": "EMAIL_EXISTS", "message": "An account with this email already exists."}) from None
    return {"user": output_profile(user), "token": create_access_token(user.id)}


@router.post("/auth/login")
def login(payload: LoginIn, db: Session = Depends(get_db)):
    user = find_user_by_email(db, payload.email)
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(401, detail={"code": "INVALID_CREDENTIALS", "message": "Email or password is incorrect."})
    return {"token": create_access_token(user.id), "user": output_profile(user)}


@router.post("/eval/token", response_model=TokenOut)
def eval_token(payload: EvalTokenIn, db: Session = Depends(get_db)):
    # Random address plus unique constraint make concurrent evaluation requests independent.
    user = User(email=f"eval-{uuid4().hex}@{settings.eval_email_domain}", password_hash=hash_password(secrets.token_urlsafe(32)), profile=UserProfile(diet=payload.diet, allergens=payload.allergens, city=payload.city, default_budget=payload.budget))
    user.cart = Cart()
    db.add(user)
    db.commit()
    return {"token": create_access_token(user.id)}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return output_profile(user)


@router.patch("/users/profile")
def update_profile(payload: ProfilePatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    profile = db.get(UserProfile, user.id)
    changes = payload.model_dump(exclude_unset=True)
    for key, value in changes.items():
        if key == "allergens" and value is None:
            value = []
        setattr(profile, key, value)
    db.commit()
    db.refresh(user)
    return output_profile(user)

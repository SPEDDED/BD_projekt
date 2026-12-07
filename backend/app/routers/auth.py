"""Logowanie."""
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm

from app.database import baza, jeden
from app.schemas import Token, UzytkownikInfo
from app.security import aktualny_uzytkownik, sprawdz_haslo, utworz_token

router = APIRouter(prefix="/auth", tags=["Logowanie"])


@router.post("/login", response_model=Token, summary="Logowanie")
def zaloguj(formularz: OAuth2PasswordRequestForm = Depends(), db=Depends(baza)):
    """Zwraca token JWT przekazywany dalej w nagłówku `Authorization: Bearer`."""
    uzytkownik = jeden(
        db,
        """
        SELECT u.id, u.login, u.haslo, u.imie, u.nazwisko, u.email, u.is_active,
               r.nazwa AS rola
        FROM uzytkownik u
          JOIN rola r ON r.id = u.rola_id
        WHERE u.login = %s
        """,
        (formularz.username.strip(),),
    )
    # wspólny komunikat - bez ujawniania, czy login istnieje
    if uzytkownik is None or not sprawdz_haslo(formularz.password, uzytkownik["haslo"]):
        raise HTTPException(status_code=401, detail="Nieprawidłowy login lub hasło.")
    if not uzytkownik["is_active"]:
        raise HTTPException(status_code=403, detail="Konto jest nieaktywne. Skontaktuj się z administratorem.")

    return {"access_token": utworz_token(uzytkownik), "token_type": "bearer", "uzytkownik": uzytkownik}


@router.get("/ja", response_model=UzytkownikInfo, summary="Dane zalogowanego użytkownika")
def ja(uzytkownik: dict = Depends(aktualny_uzytkownik)):
    return uzytkownik

"""Hasła (bcrypt), tokeny JWT i kontrola ról."""
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from app import config
from app.database import baza, jeden

# Wartości z tabeli rola
OPERATOR = "Operator druku"
PROJEKTANT = "Projektant"
ADMINISTRATOR = "Administrator"

_schemat_tokenu = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


def zakoduj_haslo(haslo: str) -> str:
    return bcrypt.hashpw(haslo.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def sprawdz_haslo(haslo: str, skrot: str) -> bool:
    try:
        return bcrypt.checkpw(haslo.encode("utf-8"), skrot.encode("utf-8"))
    except ValueError:  # uszkodzony skrót lub hasło > 72 bajty
        return False


def utworz_token(uzytkownik: dict) -> str:
    teraz = datetime.now(timezone.utc)
    dane = {
        "sub": str(uzytkownik["id"]),
        "rola": uzytkownik["rola"],
        "iat": teraz,
        "exp": teraz + timedelta(minutes=config.TOKEN_WAZNOSC_MINUT),
    }
    return jwt.encode(dane, config.SECRET_KEY, algorithm="HS256")


def aktualny_uzytkownik(
    token: Optional[str] = Depends(_schemat_tokenu),
    db=Depends(baza),
) -> dict:
    """Zalogowany użytkownik; konto sprawdzane w bazie przy każdym żądaniu."""
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Brak tokenu. Zaloguj się.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        dane = jwt.decode(token, config.SECRET_KEY, algorithms=["HS256"])
        uzytkownik_id = int(dane["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(
            status_code=401,
            detail="Token jest nieprawidłowy albo wygasł. Zaloguj się ponownie.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    uzytkownik = jeden(
        db,
        """
        SELECT u.id, u.login, u.imie, u.nazwisko, u.email, u.is_active, r.nazwa AS rola
        FROM uzytkownik u
          JOIN rola r ON r.id = u.rola_id
        WHERE u.id = %s
        """,
        (uzytkownik_id,),
    )
    if uzytkownik is None or not uzytkownik["is_active"]:
        raise HTTPException(
            status_code=401,
            detail="Konto nie istnieje albo zostało dezaktywowane.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return uzytkownik


def wymagaj_roli(*role: str):
    """Dostęp tylko dla podanych ról; administrator ma dostęp zawsze."""
    dozwolone = set(role) | {ADMINISTRATOR}

    def sprawdz(uzytkownik: dict = Depends(aktualny_uzytkownik)) -> dict:
        if uzytkownik["rola"] not in dozwolone:
            raise HTTPException(
                status_code=403,
                detail="Brak uprawnień. Ta operacja jest dostępna dla ról: "
                + ", ".join(sorted(dozwolone)) + ".",
            )
        return uzytkownik

    return sprawdz

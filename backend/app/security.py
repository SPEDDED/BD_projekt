"""
Logowanie i uprawnienia.

Jak to działa (w skrócie):
1. Pracownik wysyła login i hasło na POST /auth/login.
2. Serwer porównuje hasło ze skrótem zapisanym w bazie (bcrypt).
3. Jeśli się zgadza, serwer wydaje token - podpisany "bilet" ważny 8 godzin.
4. Przeglądarka dołącza token do każdego kolejnego zapytania
   (nagłówek "Authorization: Bearer <token>").
5. Przy każdym zapytaniu serwer sprawdza podpis tokenu, a potem w bazie,
   czy konto jest nadal aktywne i jaką ma rolę.
"""
from datetime import datetime, timedelta, timezone
from typing import Optional

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from app import config
from app.database import baza, jeden

# Nazwy ról - takie same jak w tabeli "rola"
OPERATOR = "Operator druku"
PROJEKTANT = "Projektant"
ADMINISTRATOR = "Administrator"

# Swagger pokaże przycisk "Authorize", który wysyła login i hasło na ten adres
_schemat_tokenu = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


# ---------------------------------------------------------------------------
#  Hasła
# ---------------------------------------------------------------------------

def zakoduj_haslo(haslo: str) -> str:
    """Zwraca skrót hasła (bcrypt). Z samego skrótu nie da się odczytać hasła."""
    return bcrypt.hashpw(haslo.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def sprawdz_haslo(haslo: str, skrot: str) -> bool:
    try:
        return bcrypt.checkpw(haslo.encode("utf-8"), skrot.encode("utf-8"))
    except ValueError:   # uszkodzony skrót w bazie albo hasło dłuższe niż 72 bajty
        return False


# ---------------------------------------------------------------------------
#  Tokeny
# ---------------------------------------------------------------------------

def utworz_token(uzytkownik: dict) -> str:
    teraz = datetime.now(timezone.utc)
    dane = {
        "sub": str(uzytkownik["id"]),   # kogo dotyczy token
        "rola": uzytkownik["rola"],
        "iat": teraz,                    # kiedy wydany
        "exp": teraz + timedelta(minutes=config.TOKEN_WAZNOSC_MINUT),  # do kiedy ważny
    }
    return jwt.encode(dane, config.SECRET_KEY, algorithm="HS256")


def aktualny_uzytkownik(
    token: Optional[str] = Depends(_schemat_tokenu),
    db=Depends(baza),
) -> dict:
    """
    Zależność FastAPI: zwraca zalogowanego użytkownika albo błąd 401.
    Endpoint, który jej używa, jest dostępny tylko po zalogowaniu.
    """
    if not token:
        raise HTTPException(
            status_code=401,
            detail="Brak tokenu. Zaloguj się (w Swaggerze: przycisk Authorize).",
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
    """
    Zwraca zależność, która wpuszcza tylko podane role.
    Administrator ma dostęp do wszystkiego.

    Użycie:  uzytkownik = Depends(wymagaj_roli(PROJEKTANT))
    """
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

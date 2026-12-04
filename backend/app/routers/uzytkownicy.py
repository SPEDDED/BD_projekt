"""
Konta i role (tylko administrator).

| Metoda | Adres               | Kto            | Co robi                                   |
|--------|---------------------|----------------|-------------------------------------------|
| GET    | /role               | administrator  | lista ról                                 |
| GET    | /uzytkownicy        | administrator  | lista kont (bez haseł)                    |
| POST   | /uzytkownicy        | administrator  | nowe konto                                |
| PATCH  | /uzytkownicy/{id}   | administrator  | zmiana danych, roli, hasła, przywrócenie  |
| DELETE | /uzytkownicy/{id}   | administrator  | dezaktywacja konta                        |
"""
from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import aktywny_lub_blad, baza, jeden, pobierz_lub_404, wiele, wstaw, wykonaj, zaktualizuj
from app.schemas import Komunikat, UzytkownikNowy, UzytkownikZmiana
from app.security import ADMINISTRATOR, wymagaj_roli, zakoduj_haslo

router = APIRouter(tags=["Konta i role"])
tylko_admin = wymagaj_roli(ADMINISTRATOR)

# Uwaga: nigdy nie zwracamy kolumny "haslo"
_ZAPYTANIE_KONT = """
    SELECT u.id, u.login, u.imie, u.nazwisko, u.email, u.rola_id, r.nazwa AS rola,
           u.is_active, u.created_at, u.updated_at
    FROM uzytkownik u
      JOIN rola r ON r.id = u.rola_id
"""


@router.get("/role", summary="Lista ról")
def lista_rol(db=Depends(baza), _u=Depends(tylko_admin)):
    return wiele(db, "SELECT id, nazwa, is_active FROM rola ORDER BY id")


@router.get("/uzytkownicy", summary="Lista kont")
def lista_kont(tylko_aktywne: bool = Query(True), db=Depends(baza), _u=Depends(tylko_admin)):
    warunek = "WHERE u.is_active" if tylko_aktywne else ""
    return wiele(db, f"{_ZAPYTANIE_KONT} {warunek} ORDER BY u.nazwisko, u.imie")


@router.post("/uzytkownicy", status_code=201, summary="Nowe konto")
def dodaj_konto(dane: UzytkownikNowy, db=Depends(baza), _u=Depends(tylko_admin)):
    """Hasło jest zapisywane w bazie wyłącznie jako skrót bcrypt."""
    aktywny_lub_blad(db, "rola", dane.rola_id, "rola")
    nowe_id = wstaw(
        db,
        """
        INSERT INTO uzytkownik (login, haslo, imie, nazwisko, email, rola_id)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (dane.login, zakoduj_haslo(dane.haslo), dane.imie, dane.nazwisko, dane.email, dane.rola_id),
    )
    db.commit()
    return jeden(db, _ZAPYTANIE_KONT + " WHERE u.id = %s", (nowe_id,))


@router.patch("/uzytkownicy/{uzytkownik_id}", summary="Zmiana konta")
def zmien_konto(uzytkownik_id: int, dane: UzytkownikZmiana, db=Depends(baza),
                admin=Depends(tylko_admin)):
    konto = pobierz_lub_404(db, "uzytkownik", uzytkownik_id, "użytkownik")
    zmiany = dane.model_dump(exclude_unset=True)

    zmiana_roli = "rola_id" in zmiany and zmiany["rola_id"] != konto["rola_id"]
    if uzytkownik_id == admin["id"] and (zmiany.get("is_active") is False or zmiana_roli):
        raise HTTPException(status_code=400,
                            detail="Nie możesz odebrać sobie roli administratora ani dezaktywować własnego konta.")
    if "rola_id" in zmiany:
        aktywny_lub_blad(db, "rola", zmiany["rola_id"], "rola")
    if "haslo" in zmiany:
        zmiany["haslo"] = zakoduj_haslo(zmiany["haslo"])

    zaktualizuj(db, "uzytkownik", uzytkownik_id, zmiany)
    db.commit()
    return jeden(db, _ZAPYTANIE_KONT + " WHERE u.id = %s", (uzytkownik_id,))


@router.delete("/uzytkownicy/{uzytkownik_id}", response_model=Komunikat, summary="Dezaktywacja konta")
def dezaktywuj_konto(uzytkownik_id: int, db=Depends(baza), admin=Depends(tylko_admin)):
    """Konto nie jest usuwane - jego wydruki i wersje plików muszą mieć autora."""
    if uzytkownik_id == admin["id"]:
        raise HTTPException(status_code=400, detail="Nie możesz dezaktywować własnego konta.")
    pobierz_lub_404(db, "uzytkownik", uzytkownik_id, "użytkownik")
    wykonaj(db, "UPDATE uzytkownik SET is_active = FALSE WHERE id = %s", (uzytkownik_id,))
    db.commit()
    return {"komunikat": f"Konto o id {uzytkownik_id} zostało dezaktywowane."}

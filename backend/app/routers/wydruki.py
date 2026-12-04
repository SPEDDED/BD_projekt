"""
Rejestr wydruków.

| Metoda | Adres     | Kto                         | Co robi                              |
|--------|-----------|-----------------------------|--------------------------------------|
| POST   | /wydruki  | operator druku, projektant  | rejestracja wykonanego wydruku       |
| GET    | /wydruki  | zalogowany                  | historia wydruków (z filtrami)       |
"""
from datetime import date, datetime, timedelta
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import aktywny_lub_blad, baza, jeden, wiele, wstaw
from app.schemas import WydrukNowy
from app.security import OPERATOR, PROJEKTANT, aktualny_uzytkownik, wymagaj_roli

router = APIRouter(prefix="/wydruki", tags=["Wydruki"])

_ZAPYTANIE_WYDRUKOW = """
    SELECT wd.id, wd.data_wydruku, wd.wynik, wd.uwagi,
           c.id AS czesc_id, c.nazwa AS czesc,
           w.id AS wersja_pliku_id, w.numer_wersji,
           m.nazwa AS material, d.nazwa AS drukarka,
           CONCAT(u.imie, ' ', u.nazwisko) AS operator
    FROM wydruk wd
      JOIN wersja_pliku w ON w.id = wd.wersja_pliku_id
      JOIN czesc        c ON c.id = w.czesc_id
      JOIN material     m ON m.id = wd.material_id
      JOIN drukarka     d ON d.id = wd.drukarka_id
      JOIN uzytkownik   u ON u.id = wd.operator_id
"""


@router.post("", status_code=201, summary="Rejestracja wydruku")
def zarejestruj_wydruk(
    dane: WydrukNowy,
    db=Depends(baza),
    uzytkownik=Depends(wymagaj_roli(OPERATOR, PROJEKTANT)),
):
    """
    Zapisuje wykonany wydruk. Operatorem jest zalogowany użytkownik.
    Nie można użyć wycofanej wersji, materiału ani drukarki.
    """
    aktywny_lub_blad(db, "wersja_pliku", dane.wersja_pliku_id, "wersja pliku")
    aktywny_lub_blad(db, "material", dane.material_id, "materiał")
    aktywny_lub_blad(db, "drukarka", dane.drukarka_id, "drukarka")

    nowe_id = wstaw(
        db,
        """
        INSERT INTO wydruk (wersja_pliku_id, material_id, drukarka_id, operator_id,
                            data_wydruku, wynik, uwagi)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (dane.wersja_pliku_id, dane.material_id, dane.drukarka_id, uzytkownik["id"],
         dane.data_wydruku or datetime.now(), dane.wynik, dane.uwagi),
    )
    db.commit()
    return jeden(db, _ZAPYTANIE_WYDRUKOW + " WHERE wd.id = %s", (nowe_id,))


@router.get("", summary="Historia wydruków")
def lista_wydrukow(
    czesc_id: Optional[int] = Query(None, gt=0, description="Tylko wydruki tej części (wszystkie wersje)"),
    wersja_pliku_id: Optional[int] = Query(None, gt=0),
    wynik: Optional[Literal["udany", "nieudany"]] = Query(None),
    od: Optional[date] = Query(None, description="Od dnia (włącznie), RRRR-MM-DD"),
    do: Optional[date] = Query(None, description="Do dnia (włącznie), RRRR-MM-DD"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db=Depends(baza),
    _uzytkownik=Depends(aktualny_uzytkownik),
):
    if od and do and od > do:
        raise HTTPException(status_code=422, detail="Data 'od' nie może być późniejsza niż data 'do'.")
    warunki = ["wd.is_active"]
    parametry = []
    if czesc_id:
        warunki.append("w.czesc_id = %s")
        parametry.append(czesc_id)
    if wersja_pliku_id:
        warunki.append("wd.wersja_pliku_id = %s")
        parametry.append(wersja_pliku_id)
    if wynik:
        warunki.append("wd.wynik = %s")
        parametry.append(wynik)
    if od:
        warunki.append("wd.data_wydruku >= %s")
        parametry.append(od)
    if do:
        warunki.append("wd.data_wydruku < %s")       # < następny dzień = cały dzień "do"
        parametry.append(do + timedelta(days=1))
    return wiele(
        db,
        _ZAPYTANIE_WYDRUKOW + " WHERE " + " AND ".join(warunki)
        + " ORDER BY wd.data_wydruku DESC LIMIT %s OFFSET %s",
        [*parametry, limit, offset],
    )

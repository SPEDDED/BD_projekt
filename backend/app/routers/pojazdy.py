"""
Pojazdy: modele i generacje (marki są w slowniki.py).

Hierarchia: marka -> model -> generacja (np. Volkswagen -> Golf -> V 2003–2008).

| Metoda | Adres              | Kto            | Co robi                                |
|--------|--------------------|----------------|----------------------------------------|
| GET    | /modele            | zalogowany     | lista modeli (filtr: marka_id)         |
| POST   | /modele            | administrator  | dodanie modelu                         |
| PATCH  | /modele/{id}       | administrator  | zmiana / przywrócenie                  |
| DELETE | /modele/{id}       | administrator  | dezaktywacja                           |
| GET    | /generacje         | zalogowany     | lista generacji (filtr: model, marka)  |
| POST   | /generacje         | administrator  | dodanie generacji                      |
| PATCH  | /generacje/{id}    | administrator  | zmiana / przywrócenie                  |
| DELETE | /generacje/{id}    | administrator  | dezaktywacja                           |
"""
from typing import Optional

from fastapi import APIRouter, Depends, Query

from app.database import (
    aktywny_lub_blad, baza, jeden, pobierz_lub_404, wiele, wstaw, wykonaj, zaktualizuj,
)
from app.schemas import (
    GeneracjaNowa, GeneracjaZmiana, Komunikat, ModelPojazduNowy, ModelPojazduZmiana,
)
from app.security import ADMINISTRATOR, aktualny_uzytkownik, wymagaj_roli

router = APIRouter(tags=["Pojazdy"])

_ZAPYTANIE_MODELI = """
    SELECT mp.id, mp.nazwa, mp.marka_id, ma.nazwa AS marka, mp.is_active
    FROM model_pojazdu mp
      JOIN marka ma ON ma.id = mp.marka_id
"""

_ZAPYTANIE_GENERACJI = """
    SELECT g.id, g.oznaczenie, g.rok_od, g.rok_do, g.model_pojazdu_id,
           mp.nazwa AS model, ma.id AS marka_id, ma.nazwa AS marka, g.is_active
    FROM generacja g
      JOIN model_pojazdu mp ON mp.id = g.model_pojazdu_id
      JOIN marka         ma ON ma.id = mp.marka_id
"""


# ===========================================================================
#  Modele pojazdów
# ===========================================================================

@router.get("/modele", summary="Lista modeli pojazdów")
def lista_modeli(
    marka_id: Optional[int] = Query(None, gt=0),
    tylko_aktywne: bool = Query(True),
    db=Depends(baza),
    _u=Depends(aktualny_uzytkownik),
):
    warunki, parametry = [], []
    if marka_id:
        warunki.append("mp.marka_id = %s")
        parametry.append(marka_id)
    if tylko_aktywne:
        warunki.append("mp.is_active")
    gdzie = ("WHERE " + " AND ".join(warunki)) if warunki else ""
    return wiele(db, f"{_ZAPYTANIE_MODELI} {gdzie} ORDER BY ma.nazwa, mp.nazwa", parametry)


@router.post("/modele", status_code=201, summary="Dodanie modelu pojazdu")
def dodaj_model(dane: ModelPojazduNowy, db=Depends(baza), _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    aktywny_lub_blad(db, "marka", dane.marka_id, "marka")
    nowe_id = wstaw(db, "INSERT INTO model_pojazdu (marka_id, nazwa) VALUES (%s, %s)",
                    (dane.marka_id, dane.nazwa))
    db.commit()
    return jeden(db, _ZAPYTANIE_MODELI + " WHERE mp.id = %s", (nowe_id,))


@router.patch("/modele/{model_id}", summary="Zmiana modelu pojazdu")
def zmien_model(model_id: int, dane: ModelPojazduZmiana, db=Depends(baza),
                _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    pobierz_lub_404(db, "model_pojazdu", model_id, "model pojazdu")
    zmiany = dane.model_dump(exclude_unset=True)
    if "marka_id" in zmiany:
        aktywny_lub_blad(db, "marka", zmiany["marka_id"], "marka")
    zaktualizuj(db, "model_pojazdu", model_id, zmiany)
    db.commit()
    return jeden(db, _ZAPYTANIE_MODELI + " WHERE mp.id = %s", (model_id,))


@router.delete("/modele/{model_id}", response_model=Komunikat, summary="Dezaktywacja modelu pojazdu")
def dezaktywuj_model(model_id: int, db=Depends(baza), _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    pobierz_lub_404(db, "model_pojazdu", model_id, "model pojazdu")
    wykonaj(db, "UPDATE model_pojazdu SET is_active = FALSE WHERE id = %s", (model_id,))
    db.commit()
    return {"komunikat": f"Dezaktywowano: model pojazdu o id {model_id}."}


# ===========================================================================
#  Generacje
# ===========================================================================

@router.get("/generacje", summary="Lista generacji")
def lista_generacji(
    model_pojazdu_id: Optional[int] = Query(None, gt=0),
    marka_id: Optional[int] = Query(None, gt=0),
    tylko_aktywne: bool = Query(True),
    db=Depends(baza),
    _u=Depends(aktualny_uzytkownik),
):
    warunki, parametry = [], []
    if model_pojazdu_id:
        warunki.append("g.model_pojazdu_id = %s")
        parametry.append(model_pojazdu_id)
    if marka_id:
        warunki.append("ma.id = %s")
        parametry.append(marka_id)
    if tylko_aktywne:
        warunki.append("g.is_active")
    gdzie = ("WHERE " + " AND ".join(warunki)) if warunki else ""
    return wiele(db, f"{_ZAPYTANIE_GENERACJI} {gdzie} ORDER BY ma.nazwa, mp.nazwa, g.rok_od", parametry)


@router.post("/generacje", status_code=201, summary="Dodanie generacji")
def dodaj_generacje(dane: GeneracjaNowa, db=Depends(baza), _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    aktywny_lub_blad(db, "model_pojazdu", dane.model_pojazdu_id, "model pojazdu")
    nowe_id = wstaw(
        db,
        "INSERT INTO generacja (model_pojazdu_id, oznaczenie, rok_od, rok_do) VALUES (%s, %s, %s, %s)",
        (dane.model_pojazdu_id, dane.oznaczenie, dane.rok_od, dane.rok_do),
    )
    db.commit()
    return jeden(db, _ZAPYTANIE_GENERACJI + " WHERE g.id = %s", (nowe_id,))


@router.patch("/generacje/{generacja_id}", summary="Zmiana generacji")
def zmien_generacje(generacja_id: int, dane: GeneracjaZmiana, db=Depends(baza),
                    _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    """
    Zgodność lat (rok_do >= rok_od) przy zmianie tylko jednego z nich
    sprawdza baza (ograniczenie chk_generacja_lata).
    """
    pobierz_lub_404(db, "generacja", generacja_id, "generacja")
    zaktualizuj(db, "generacja", generacja_id, dane.model_dump(exclude_unset=True))
    db.commit()
    return jeden(db, _ZAPYTANIE_GENERACJI + " WHERE g.id = %s", (generacja_id,))


@router.delete("/generacje/{generacja_id}", response_model=Komunikat, summary="Dezaktywacja generacji")
def dezaktywuj_generacje(generacja_id: int, db=Depends(baza), _u=Depends(wymagaj_roli(ADMINISTRATOR))):
    pobierz_lub_404(db, "generacja", generacja_id, "generacja")
    wykonaj(db, "UPDATE generacja SET is_active = FALSE WHERE id = %s", (generacja_id,))
    db.commit()
    return {"komunikat": f"Dezaktywowano: generacja o id {generacja_id}."}

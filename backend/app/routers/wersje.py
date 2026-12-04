"""
Wersje plików modeli.

| Metoda | Adres                          | Kto                         | Co robi                                   |
|--------|--------------------------------|-----------------------------|-------------------------------------------|
| GET    | /czesci/{id}/wersje            | zalogowany                  | historia wersji części                    |
| POST   | /czesci/{id}/wersje            | projektant                  | nowa wersja (PROCEDURA + TRANSAKCJA, operacja 3) |
| GET    | /czesci/{id}/plik              | zalogowany                  | pobranie pliku aktualnej wersji           |
| GET    | /wersje/{id}/plik              | zalogowany                  | pobranie pliku wybranej wersji            |
| POST   | /wersje/{id}/weryfikacja       | operator druku, projektant  | oznaczenie wersji jako sprawdzonej        |

Pliki modeli są wydawane wyłącznie zalogowanym pracownikom - klient firmy
nie ma konta, więc nie może ich pobrać (a serwer działa tylko w sieci firmy).
"""
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from app.database import aktywny_lub_blad, baza, jeden, pobierz_lub_404, wiele, wstaw, wykonaj
from app.pliki import (
    TYPY_MIME, nazwa_do_pobrania, sciezka_do_wydania, usun_plik, zapisz_plik_modelu,
)
from app.schemas import WeryfikacjaNowa
from app.security import OPERATOR, PROJEKTANT, aktualny_uzytkownik, wymagaj_roli

router = APIRouter(tags=["Wersje plików"])


@router.get("/czesci/{czesc_id}/wersje", summary="Historia wersji części")
def historia_wersji(czesc_id: int, db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
    pobierz_lub_404(db, "czesc", czesc_id, "część")
    return wiele(
        db,
        """
        SELECT w.id, w.numer_wersji, w.format_pliku, w.komentarz, w.czy_aktualna,
               CONCAT(u.imie, ' ', u.nazwisko) AS autor, w.created_at AS dodano,
               (wer.id IS NOT NULL) AS sprawdzona, wer.data_weryfikacji
        FROM wersja_pliku w
          JOIN uzytkownik u ON u.id = w.autor_id
          LEFT JOIN weryfikacja_wersji wer ON wer.wersja_pliku_id = w.id AND wer.is_active
        WHERE w.czesc_id = %s
        ORDER BY w.numer_wersji DESC
        """,
        (czesc_id,),
    )


# ===========================================================================
#  OPERACJA 3: nowa wersja pliku - procedura dodaj_wersje_pliku
# ===========================================================================

@router.post("/czesci/{czesc_id}/wersje", status_code=201,
             summary="Dodanie nowej wersji pliku (operacja 3, procedura)")
def dodaj_wersje(
    czesc_id: int,
    plik: UploadFile = File(..., description="Plik modelu STL lub 3MF, maks. 100 MB"),
    komentarz: Optional[str] = Form(None, max_length=500, description="Co się zmieniło w tej wersji",
                                    examples=["Poprawione mocowanie"]),
    db=Depends(baza),
    uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    """
    1. Zapisuje plik na dysku serwera.
    2. Wywołuje procedurę **dodaj_wersje_pliku**, która w jednej transakcji
       zdejmuje oznaczenie "aktualna" ze starej wersji i dodaje nową
       (numer o 1 większy) jako aktualną.
    3. Jeśli procedura zgłosi błąd, plik jest usuwany z dysku, a stara
       wersja zostaje aktualna (procedura sama robi ROLLBACK).
    """
    aktywny_lub_blad(db, "czesc", czesc_id, "część")
    sciezka, format_pliku = zapisz_plik_modelu(plik, czesc_id)
    try:
        wykonaj(db, "CALL dodaj_wersje_pliku(%s, %s, %s, %s, %s)",
                (czesc_id, sciezka, format_pliku, komentarz, uzytkownik["id"]))
        db.commit()
    except Exception:
        db.rollback()
        usun_plik(sciezka)
        raise
    return jeden(
        db,
        """
        SELECT id, czesc_id, numer_wersji, format_pliku, komentarz, czy_aktualna, created_at
        FROM wersja_pliku
        WHERE czesc_id = %s AND czy_aktualna
        """,
        (czesc_id,),
    )


# ===========================================================================
#  Pobieranie plików
# ===========================================================================

def _wydaj_plik(wersja: dict) -> FileResponse:
    return FileResponse(
        sciezka_do_wydania(wersja["sciezka_pliku"]),
        media_type=TYPY_MIME.get(wersja["format_pliku"], "application/octet-stream"),
        filename=nazwa_do_pobrania(wersja["czesc"], wersja["numer_wersji"], wersja["format_pliku"]),
    )


_ZAPYTANIE_WERSJI = """
    SELECT w.id, w.sciezka_pliku, w.format_pliku, w.numer_wersji, c.nazwa AS czesc
    FROM wersja_pliku w
      JOIN czesc c ON c.id = w.czesc_id
"""


@router.get("/czesci/{czesc_id}/plik", summary="Pobranie pliku aktualnej wersji",
            response_class=FileResponse)
def pobierz_aktualny_plik(czesc_id: int, db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
    pobierz_lub_404(db, "czesc", czesc_id, "część")
    wersja = jeden(db, _ZAPYTANIE_WERSJI + " WHERE w.czesc_id = %s AND w.czy_aktualna", (czesc_id,))
    if wersja is None:
        raise HTTPException(status_code=404, detail="Ta część nie ma jeszcze żadnej wersji pliku.")
    return _wydaj_plik(wersja)


@router.get("/wersje/{wersja_id}/plik", summary="Pobranie pliku wybranej wersji",
            response_class=FileResponse)
def pobierz_plik_wersji(wersja_id: int, db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
    wersja = jeden(db, _ZAPYTANIE_WERSJI + " WHERE w.id = %s", (wersja_id,))
    if wersja is None:
        raise HTTPException(status_code=404, detail=f"Nie znaleziono: wersja pliku o id {wersja_id}.")
    return _wydaj_plik(wersja)


# ===========================================================================
#  Weryfikacja wersji (powiązanie jeden do jednego)
# ===========================================================================

@router.post("/wersje/{wersja_id}/weryfikacja", status_code=201,
             summary="Oznaczenie wersji jako sprawdzonej")
def zweryfikuj_wersje(
    wersja_id: int,
    dane: Optional[WeryfikacjaNowa] = None,
    db=Depends(baza),
    uzytkownik=Depends(wymagaj_roli(OPERATOR, PROJEKTANT)),
):
    """
    Wersję można oznaczyć jako sprawdzoną tylko wtedy, gdy:
    - istnieje i jest aktywna,
    - nie była wcześniej zweryfikowana (jedna wersja = najwyżej jedna weryfikacja),
    - ma co najmniej jeden **udany** wydruk.
    """
    aktywny_lub_blad(db, "wersja_pliku", wersja_id, "wersja pliku")
    if jeden(db, "SELECT id FROM weryfikacja_wersji WHERE wersja_pliku_id = %s", (wersja_id,)):
        raise HTTPException(status_code=409, detail="Ta wersja pliku została już zweryfikowana.")
    udany = jeden(
        db,
        "SELECT id FROM wydruk WHERE wersja_pliku_id = %s AND wynik = 'udany' AND is_active LIMIT 1",
        (wersja_id,),
    )
    if udany is None:
        raise HTTPException(
            status_code=400,
            detail="Wersji nie można zweryfikować bez udanego wydruku testowego. Najpierw zarejestruj wydruk.",
        )
    nowe_id = wstaw(
        db,
        "INSERT INTO weryfikacja_wersji (wersja_pliku_id, zweryfikowal_id, uwagi) VALUES (%s, %s, %s)",
        (wersja_id, uzytkownik["id"], dane.uwagi if dane else None),
    )
    db.commit()
    return jeden(
        db,
        """
        SELECT wer.id, wer.wersja_pliku_id, CONCAT(u.imie, ' ', u.nazwisko) AS zweryfikowal,
               wer.data_weryfikacji, wer.uwagi
        FROM weryfikacja_wersji wer
          JOIN uzytkownik u ON u.id = wer.zweryfikowal_id
        WHERE wer.id = %s
        """,
        (nowe_id,),
    )

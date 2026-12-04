"""
Katalog części (modeli 3D).

| Metoda | Adres                                   | Kto                  | Co robi                                         |
|--------|-----------------------------------------|----------------------|-------------------------------------------------|
| GET    | /czesci                                 | zalogowany           | wyszukiwanie z filtrami (OPERACJA 1)            |
| GET    | /czesci/{id}                            | zalogowany           | szczegóły: wersja, pojazdy, zalecenia druku     |
| POST   | /czesci                                 | projektant           | nowy model + plik + pojazdy + zalecenia (TRANSAKCJA) |
| PATCH  | /czesci/{id}                            | projektant           | zmiana nazwy, opisu, kategorii                  |
| DELETE | /czesci/{id}                            | projektant           | dezaktywacja (wiersz zostaje w bazie)           |
| PUT    | /czesci/{id}/pojazdy                    | projektant           | ustawienie listy pasujących pojazdów (TRANSAKCJA) |
| PUT    | /czesci/{id}/zalecenia/{material_id}    | projektant           | dodanie lub zmiana zaleceń druku                |
| DELETE | /czesci/{id}/zalecenia/{material_id}    | projektant           | wycofanie zaleceń dla materiału                 |
"""
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter, ValidationError

from app.database import (
    aktywny_lub_blad, baza, jeden, pobierz_lub_404, wiele, wstaw, wykonaj, zaktualizuj,
)
from app.pliki import sprawdz_rozszerzenie, usun_plik, zapisz_plik_modelu
from app.schemas import (
    CzescZmiana, Komunikat, PojazdyCzesci, WynikWyszukiwania,
    ZaleceniaDruku, ZaleceniaDrukuZMaterialem,
)
from app.security import PROJEKTANT, aktualny_uzytkownik, wymagaj_roli

router = APIRouter(prefix="/czesci", tags=["Katalog części"])


# ===========================================================================
#  OPERACJA 1: wyszukiwanie części (widok v_katalog_czesci + JOIN)
# ===========================================================================

@router.get("", response_model=WynikWyszukiwania, summary="Wyszukiwanie części (operacja 1)")
def wyszukaj_czesci(
    generacja_id: Optional[int] = Query(None, gt=0, description="Pojazd: id generacji, np. 1 = VW Golf V"),
    kategoria_id: Optional[int] = Query(None, gt=0),
    material_id: Optional[int] = Query(None, gt=0, description="Tylko części z zaleceniami dla tego materiału"),
    fraza: Optional[str] = Query(None, min_length=1, max_length=100, description="Fragment nazwy, np. klips"),
    tylko_sprawdzone: bool = Query(False, description="Tylko części, których aktualna wersja jest sprawdzona"),
    limit: int = Query(50, ge=1, le=200, description="Ile wyników na stronę"),
    offset: int = Query(0, ge=0, description="Ile wyników pominąć (stronicowanie)"),
    db=Depends(baza),
    _uzytkownik=Depends(aktualny_uzytkownik),
):
    """
    Zwraca części pasujące do filtrów. Każdy filtr jest opcjonalny.
    Dane pochodzą z widoku **v_katalog_czesci** (część + kategoria + aktualna
    wersja + czy sprawdzona), a pojazd dołączamy przez tabelę czesc_generacja.
    """
    # Jeśli ktoś podał nieistniejący pojazd / kategorię / materiał -> 404,
    # zamiast pustej listy, która wyglądałaby jak "brak części".
    if generacja_id:
        pobierz_lub_404(db, "generacja", generacja_id, "generacja")
    if kategoria_id:
        pobierz_lub_404(db, "kategoria", kategoria_id, "kategoria")
    if material_id:
        pobierz_lub_404(db, "material", material_id, "materiał")

    # Warunki dokładamy tylko dla podanych filtrów. Wartości idą jako %s.
    zlaczenie = ""
    warunki = []
    parametry = []
    if generacja_id:
        zlaczenie = "JOIN czesc_generacja cg ON cg.czesc_id = v.czesc_id AND cg.is_active"
        warunki.append("cg.generacja_id = %s")
        parametry.append(generacja_id)
    if kategoria_id:
        warunki.append("v.kategoria_id = %s")
        parametry.append(kategoria_id)
    if fraza:
        # znaki % i _ w LIKE mają specjalne znaczenie, więc je "uciszamy"
        fraza_bezpieczna = fraza.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        warunki.append("v.czesc LIKE %s")
        parametry.append(f"%{fraza_bezpieczna}%")
    if material_id:
        warunki.append(
            "EXISTS (SELECT 1 FROM profil_druku pd "
            "WHERE pd.czesc_id = v.czesc_id AND pd.material_id = %s AND pd.is_active)"
        )
        parametry.append(material_id)
    if tylko_sprawdzone:
        warunki.append("v.sprawdzona = 'tak'")
    gdzie = ("WHERE " + " AND ".join(warunki)) if warunki else ""

    liczba = jeden(db, f"SELECT COUNT(*) AS liczba FROM v_katalog_czesci v {zlaczenie} {gdzie}", parametry)

    wyniki = wiele(
        db,
        f"""
        SELECT v.czesc_id, v.czesc, v.kategoria_id, v.kategoria,
               v.wersja_id, v.aktualna_wersja, v.sprawdzona,
               (SELECT GROUP_CONCAT(m.nazwa ORDER BY m.nazwa SEPARATOR ', ')
                FROM profil_druku pd
                  JOIN material m ON m.id = pd.material_id
                WHERE pd.czesc_id = v.czesc_id AND pd.is_active) AS zalecane_materialy
        FROM v_katalog_czesci v {zlaczenie}
        {gdzie}
        ORDER BY v.czesc
        LIMIT %s OFFSET %s
        """,
        [*parametry, limit, offset],
    )
    for wiersz in wyniki:
        wiersz["sprawdzona"] = wiersz["sprawdzona"] == "tak"   # widok zwraca 'tak'/'nie'

    return {"liczba_wynikow": liczba["liczba"], "wyniki": wyniki}


# ===========================================================================
#  Szczegóły części
# ===========================================================================

def pobierz_szczegoly(db, czesc_id: int) -> dict:
    czesc = jeden(
        db,
        """
        SELECT c.id, c.nazwa, c.opis, c.kategoria_id, k.nazwa AS kategoria,
               c.autor_id, CONCAT(u.imie, ' ', u.nazwisko) AS autor,
               c.created_at, c.updated_at, c.is_active
        FROM czesc c
          JOIN kategoria  k ON k.id = c.kategoria_id
          JOIN uzytkownik u ON u.id = c.autor_id
        WHERE c.id = %s
        """,
        (czesc_id,),
    )
    if czesc is None:
        raise HTTPException(status_code=404, detail=f"Nie znaleziono: część o id {czesc_id}.")

    czesc["aktualna_wersja"] = jeden(
        db,
        """
        SELECT w.id, w.numer_wersji, w.format_pliku, w.komentarz, w.created_at,
               (wer.id IS NOT NULL) AS sprawdzona
        FROM wersja_pliku w
          LEFT JOIN weryfikacja_wersji wer ON wer.wersja_pliku_id = w.id AND wer.is_active
        WHERE w.czesc_id = %s AND w.czy_aktualna
        """,
        (czesc_id,),
    )
    czesc["pojazdy"] = wiele(
        db,
        """
        SELECT g.id AS generacja_id, ma.nazwa AS marka, mp.nazwa AS model,
               g.oznaczenie, g.rok_od, g.rok_do
        FROM czesc_generacja cg
          JOIN generacja     g  ON g.id  = cg.generacja_id
          JOIN model_pojazdu mp ON mp.id = g.model_pojazdu_id
          JOIN marka         ma ON ma.id = mp.marka_id
        WHERE cg.czesc_id = %s AND cg.is_active
        ORDER BY ma.nazwa, mp.nazwa, g.rok_od
        """,
        (czesc_id,),
    )
    czesc["zalecenia_druku"] = wiele(
        db,
        """
        SELECT pd.material_id, m.nazwa AS material, pd.temp_dyszy, pd.temp_stolu,
               pd.wysokosc_warstwy, pd.wypelnienie, pd.nawiew, pd.uwagi
        FROM profil_druku pd
          JOIN material m ON m.id = pd.material_id
        WHERE pd.czesc_id = %s AND pd.is_active
        ORDER BY m.nazwa
        """,
        (czesc_id,),
    )
    return czesc


@router.get("/{czesc_id}", summary="Szczegóły części")
def szczegoly_czesci(czesc_id: int, db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
    """Dane części, aktualna wersja pliku, pasujące pojazdy i zalecenia druku."""
    return pobierz_szczegoly(db, czesc_id)


# ===========================================================================
#  Dodanie modelu - TRANSAKCJA na 4 tabelach
# ===========================================================================

_LISTA_ZALECEN = TypeAdapter(list[ZaleceniaDrukuZMaterialem])


def _lista_id(wartosci: list[str], pole: str) -> list[int]:
    """Formularz może przysłać "1,2,3" albo osobno 1, 2, 3 - obie formy są OK."""
    wynik = []
    for wartosc in wartosci:
        for kawalek in str(wartosc).split(","):
            kawalek = kawalek.strip()
            if not kawalek:
                continue
            if not kawalek.isdigit() or int(kawalek) == 0:
                raise HTTPException(status_code=422, detail=f"Pole '{pole}': '{kawalek}' nie jest poprawnym id.")
            wynik.append(int(kawalek))
    return list(dict.fromkeys(wynik))


def _odczytaj_zalecenia(tekst: Optional[str]) -> list[ZaleceniaDrukuZMaterialem]:
    if not tekst or not tekst.strip():
        return []
    try:
        zalecenia = _LISTA_ZALECEN.validate_json(tekst)
    except ValidationError as blad:
        # te same polskie komunikaty co dla zwykłych danych JSON
        raise RequestValidationError(
            [{**b, "loc": ("zalecenia_druku", *b["loc"])} for b in blad.errors()]
        )
    materialy = [z.material_id for z in zalecenia]
    if len(materialy) != len(set(materialy)):
        raise HTTPException(status_code=422, detail="Każdy materiał może wystąpić w zaleceniach tylko raz.")
    return zalecenia


@router.post("", status_code=201, summary="Dodanie modelu z plikiem (transakcja)")
def dodaj_czesc(
    nazwa: str = Form(..., max_length=150, description="Nazwa części"),
    kategoria_id: int = Form(..., gt=0),
    plik: UploadFile = File(..., description="Plik modelu STL lub 3MF, maks. 100 MB"),
    opis: Optional[str] = Form(None, max_length=2000, examples=["Zaślepka maskująca śrubę mocowania lusterka"]),
    komentarz: Optional[str] = Form(None, max_length=500, description="Komentarz do pierwszej wersji",
                                    examples=["Pierwsza wersja"]),
    generacje: list[str] = Form([], description="Id generacji pojazdów, np. 1,2", examples=[["1,2"]]),
    zalecenia_druku: Optional[str] = Form(
        None,
        description='Lista zaleceń w formacie JSON, np. [{"material_id": 2, "temp_dyszy": 240, '
                    '"temp_stolu": 80, "wysokosc_warstwy": 0.2, "wypelnienie": 40, "nawiew": 50}]',
    ),
    db=Depends(baza),
    uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    """
    Odpowiada przyciskowi **Zapisz model** z makiety. W jednej transakcji:

    1. dodaje część (tabela `czesc`),
    2. zapisuje plik na dysku i dodaje wersję nr 1 jako aktualną (`wersja_pliku`),
    3. przypisuje pasujące pojazdy (`czesc_generacja`),
    4. zapisuje zalecenia druku (`profil_druku`).

    Jeśli którykolwiek krok się nie uda, wszystko jest cofane (ROLLBACK),
    a zapisany plik usuwany z dysku.
    """
    # --- walidacja, zanim cokolwiek zapiszemy ---
    nazwa = nazwa.strip()
    if not nazwa:
        raise HTTPException(status_code=422, detail="Nazwa części jest wymagana.")
    sprawdz_rozszerzenie(plik)
    lista_generacji = _lista_id(generacje, "generacje")
    zalecenia = _odczytaj_zalecenia(zalecenia_druku)
    aktywny_lub_blad(db, "kategoria", kategoria_id, "kategoria")
    for generacja_id in lista_generacji:
        aktywny_lub_blad(db, "generacja", generacja_id, "generacja")
    for z in zalecenia:
        aktywny_lub_blad(db, "material", z.material_id, "materiał")

    # --- transakcja ---
    sciezka = None
    try:
        # 1. część
        czesc_id = wstaw(
            db,
            "INSERT INTO czesc (nazwa, opis, kategoria_id, autor_id) VALUES (%s, %s, %s, %s)",
            (nazwa, opis, kategoria_id, uzytkownik["id"]),
        )
        # 2. plik + pierwsza wersja
        sciezka, format_pliku = zapisz_plik_modelu(plik, czesc_id)
        wstaw(
            db,
            """
            INSERT INTO wersja_pliku
              (czesc_id, numer_wersji, sciezka_pliku, format_pliku, komentarz, autor_id, czy_aktualna)
            VALUES (%s, 1, %s, %s, %s, %s, TRUE)
            """,
            (czesc_id, sciezka, format_pliku, komentarz, uzytkownik["id"]),
        )
        # 3. pojazdy
        for generacja_id in lista_generacji:
            wstaw(db, "INSERT INTO czesc_generacja (czesc_id, generacja_id) VALUES (%s, %s)",
                  (czesc_id, generacja_id))
        # 4. zalecenia druku
        for z in zalecenia:
            wstaw(
                db,
                """
                INSERT INTO profil_druku (czesc_id, material_id, temp_dyszy, temp_stolu,
                                          wysokosc_warstwy, wypelnienie, nawiew, uwagi)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (czesc_id, z.material_id, z.temp_dyszy, z.temp_stolu, z.wysokosc_warstwy,
                 z.wypelnienie, z.nawiew, z.uwagi),
            )
        db.commit()        # wszystko się udało - zapisujemy na stałe
    except Exception:
        db.rollback()      # coś się nie udało - cofamy wszystkie 4 kroki
        usun_plik(sciezka)
        raise

    return pobierz_szczegoly(db, czesc_id)


# ===========================================================================
#  Zmiana i dezaktywacja części
# ===========================================================================

@router.patch("/{czesc_id}", summary="Zmiana danych części")
def zmien_czesc(
    czesc_id: int,
    dane: CzescZmiana,
    db=Depends(baza),
    _uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    """Zmienia tylko przesłane pola. `is_active: true` przywraca wycofaną część."""
    pobierz_lub_404(db, "czesc", czesc_id, "część")
    zmiany = dane.model_dump(exclude_unset=True)
    if "kategoria_id" in zmiany:
        aktywny_lub_blad(db, "kategoria", zmiany["kategoria_id"], "kategoria")
    zaktualizuj(db, "czesc", czesc_id, zmiany)
    db.commit()
    return pobierz_szczegoly(db, czesc_id)


@router.delete("/{czesc_id}", response_model=Komunikat, summary="Dezaktywacja części")
def dezaktywuj_czesc(czesc_id: int, db=Depends(baza), _uzytkownik=Depends(wymagaj_roli(PROJEKTANT))):
    """Część znika z katalogu, ale zostaje w bazie razem z historią wersji i wydruków."""
    pobierz_lub_404(db, "czesc", czesc_id, "część")
    wykonaj(db, "UPDATE czesc SET is_active = FALSE WHERE id = %s", (czesc_id,))
    db.commit()
    return {"komunikat": f"Część o id {czesc_id} została dezaktywowana."}


# ===========================================================================
#  Pasujące pojazdy - TRANSAKCJA
# ===========================================================================

@router.put("/{czesc_id}/pojazdy", summary="Ustawienie pasujących pojazdów (transakcja)")
def ustaw_pojazdy(
    czesc_id: int,
    dane: PojazdyCzesci,
    db=Depends(baza),
    _uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    """
    Przyjmuje PEŁNĄ listę generacji, do których pasuje część.
    Generacje spoza listy są dezaktywowane, nowe - dodawane, a wcześniej
    wycofane - przywracane. Całość w jednej transakcji.
    """
    aktywny_lub_blad(db, "czesc", czesc_id, "część")
    for generacja_id in dane.generacje:
        aktywny_lub_blad(db, "generacja", generacja_id, "generacja")
    try:
        wykonaj(db, "UPDATE czesc_generacja SET is_active = FALSE WHERE czesc_id = %s", (czesc_id,))
        for generacja_id in dane.generacje:
            wykonaj(
                db,
                """
                INSERT INTO czesc_generacja (czesc_id, generacja_id) VALUES (%s, %s)
                ON DUPLICATE KEY UPDATE is_active = TRUE
                """,
                (czesc_id, generacja_id),
            )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return pobierz_szczegoly(db, czesc_id)["pojazdy"]


# ===========================================================================
#  Zalecenia druku (profil_druku)
# ===========================================================================

@router.put("/{czesc_id}/zalecenia/{material_id}", summary="Dodanie lub zmiana zaleceń druku")
def ustaw_zalecenia(
    czesc_id: int,
    material_id: int,
    dane: ZaleceniaDruku,
    db=Depends(baza),
    _uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    """
    Jeden zestaw ustawień na parę część + materiał (ograniczenie UNIQUE).
    Jeśli zestaw już istnieje, jest nadpisywany (INSERT ... ON DUPLICATE KEY UPDATE).
    """
    aktywny_lub_blad(db, "czesc", czesc_id, "część")
    aktywny_lub_blad(db, "material", material_id, "materiał")
    wykonaj(
        db,
        """
        INSERT INTO profil_druku (czesc_id, material_id, temp_dyszy, temp_stolu,
                                  wysokosc_warstwy, wypelnienie, nawiew, uwagi)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s) AS nowe
        ON DUPLICATE KEY UPDATE
          temp_dyszy = nowe.temp_dyszy, temp_stolu = nowe.temp_stolu,
          wysokosc_warstwy = nowe.wysokosc_warstwy, wypelnienie = nowe.wypelnienie,
          nawiew = nowe.nawiew, uwagi = nowe.uwagi, is_active = TRUE
        """,
        (czesc_id, material_id, dane.temp_dyszy, dane.temp_stolu, dane.wysokosc_warstwy,
         dane.wypelnienie, dane.nawiew, dane.uwagi),
    )
    db.commit()
    return pobierz_szczegoly(db, czesc_id)["zalecenia_druku"]


@router.delete("/{czesc_id}/zalecenia/{material_id}", response_model=Komunikat,
               summary="Wycofanie zaleceń druku")
def wycofaj_zalecenia(
    czesc_id: int,
    material_id: int,
    db=Depends(baza),
    _uzytkownik=Depends(wymagaj_roli(PROJEKTANT)),
):
    zmienione = wykonaj(
        db,
        "UPDATE profil_druku SET is_active = FALSE WHERE czesc_id = %s AND material_id = %s AND is_active",
        (czesc_id, material_id),
    )
    if zmienione == 0:
        raise HTTPException(status_code=404, detail="Ta część nie ma aktywnych zaleceń dla tego materiału.")
    db.commit()
    return {"komunikat": "Zalecenia druku zostały wycofane."}

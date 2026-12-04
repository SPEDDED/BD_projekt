"""
Zestawienia.

| Metoda | Adres             | Kto           | Co robi                                            |
|--------|-------------------|---------------|----------------------------------------------------|
| GET    | /raporty/wydruki  | administrator | ranking wydruków i % nieudanych (OPERACJA 2)       |
| GET    | /raporty/katalog  | zalogowany    | liczba modeli wg marki i kategorii                 |
"""
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query

from app.database import baza, wiele
from app.schemas import PozycjaRankingu
from app.security import ADMINISTRATOR, aktualny_uzytkownik, wymagaj_roli

router = APIRouter(prefix="/raporty", tags=["Zestawienia"])


# ===========================================================================
#  OPERACJA 2: ranking wydruków (GROUP BY + HAVING)
# ===========================================================================

@router.get("/wydruki", response_model=list[PozycjaRankingu],
            summary="Ranking wydruków i % nieudanych (operacja 2)")
def ranking_wydrukow(
    od: date = Query(..., description="Początek okresu, RRRR-MM-DD", examples=["2026-09-01"]),
    do: date = Query(..., description="Koniec okresu (włącznie), RRRR-MM-DD", examples=["2026-10-31"]),
    min_wydrukow: int = Query(3, ge=1, description="Pomiń części drukowane rzadziej"),
    limit: int = Query(10, ge=1, le=100),
    db=Depends(baza),
    _uzytkownik=Depends(wymagaj_roli(ADMINISTRATOR)),
):
    """
    Kolejność działania zapytania:
    **WHERE** odrzuca wydruki spoza okresu -> **GROUP BY** robi jedną grupę
    na część -> **HAVING** odrzuca grupy z małą liczbą wydruków.
    """
    if od > do:
        raise HTTPException(status_code=422, detail="Data 'od' nie może być późniejsza niż data 'do'.")
    return wiele(
        db,
        """
        SELECT c.id                                                   AS czesc_id,
               c.nazwa                                                AS czesc,
               COUNT(*)                                               AS wydruki,
               SUM(wd.wynik = 'nieudany')                             AS nieudane,
               ROUND(100 * SUM(wd.wynik = 'nieudany') / COUNT(*), 1)  AS procent_nieudanych
        FROM wydruk wd
          JOIN wersja_pliku w ON w.id = wd.wersja_pliku_id
          JOIN czesc        c ON c.id = w.czesc_id
        WHERE wd.is_active
          AND wd.data_wydruku >= %s
          AND wd.data_wydruku <  %s
        GROUP BY c.id, c.nazwa
        HAVING COUNT(*) >= %s
        ORDER BY wydruki DESC, procent_nieudanych DESC
        LIMIT %s
        """,
        (od, do + timedelta(days=1), min_wydrukow, limit),
    )


# ===========================================================================
#  Zawartość katalogu (wymaganie 07)
# ===========================================================================

@router.get("/katalog", summary="Liczba modeli wg marki i kategorii")
def zestawienie_katalogu(db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
    """
    - **wg_marki** - liczby na kafelkach marek w katalogu,
    - **wg_marki_i_kategorii** - szczegółowe zestawienie.

    COUNT(DISTINCT c.id): część pasująca do kilku generacji tej samej
    marki jest liczona tylko raz.
    """
    zlaczenia = """
        FROM czesc c
          JOIN kategoria       k  ON k.id  = c.kategoria_id
          JOIN czesc_generacja cg ON cg.czesc_id = c.id AND cg.is_active
          JOIN generacja       g  ON g.id  = cg.generacja_id
          JOIN model_pojazdu   mp ON mp.id = g.model_pojazdu_id
          JOIN marka           ma ON ma.id = mp.marka_id
        WHERE c.is_active
    """
    return {
        "wg_marki": wiele(
            db,
            "SELECT ma.id AS marka_id, ma.nazwa AS marka, COUNT(DISTINCT c.id) AS liczba_modeli"
            + zlaczenia + " GROUP BY ma.id, ma.nazwa ORDER BY liczba_modeli DESC, ma.nazwa",
        ),
        "wg_marki_i_kategorii": wiele(
            db,
            "SELECT ma.nazwa AS marka, k.nazwa AS kategoria, COUNT(DISTINCT c.id) AS liczba_modeli"
            + zlaczenia + " GROUP BY ma.nazwa, k.nazwa ORDER BY ma.nazwa, k.nazwa",
        ),
    }

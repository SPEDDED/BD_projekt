"""Dostęp do bazy MySQL i tłumaczenie błędów bazy na odpowiedzi HTTP."""
import re
from typing import Any, Optional

import pymysql
from fastapi import HTTPException
from pymysql.constants import CR, ER
from pymysql.cursors import DictCursor

from app import config

ER_CHECK_CONSTRAINT_VIOLATED = 3819
ER_SIGNAL_EXCEPTION = 1644

# MySQL zwraca BOOLEAN jako TINYINT
KOLUMNY_LOGICZNE = {"is_active", "czy_aktualna", "sprawdzona"}


def polacz() -> pymysql.connections.Connection:
    return pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        database=config.DB_NAME,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


def baza():
    """Połączenie na czas jednego żądania; niezatwierdzone zmiany są wycofywane przy błędzie."""
    db = polacz()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _popraw_typy(wiersz: Optional[dict]) -> Optional[dict]:
    if wiersz:
        for kolumna in KOLUMNY_LOGICZNE & wiersz.keys():
            if isinstance(wiersz[kolumna], int):  # 'tak'/'nie' z widoku zostaje tekstem
                wiersz[kolumna] = bool(wiersz[kolumna])
    return wiersz


def jeden(db, sql: str, parametry: Any = ()) -> Optional[dict]:
    with db.cursor() as kursor:
        kursor.execute(sql, parametry)
        return _popraw_typy(kursor.fetchone())


def wiele(db, sql: str, parametry: Any = ()) -> list[dict]:
    with db.cursor() as kursor:
        kursor.execute(sql, parametry)
        return [_popraw_typy(w) for w in kursor.fetchall()]


def wstaw(db, sql: str, parametry: Any = ()) -> int:
    """INSERT; zwraca id nowego wiersza."""
    with db.cursor() as kursor:
        kursor.execute(sql, parametry)
        return kursor.lastrowid


def wykonaj(db, sql: str, parametry: Any = ()) -> int:
    """UPDATE / DELETE / CALL; zwraca liczbę zmienionych wierszy."""
    with db.cursor() as kursor:
        kursor.execute(sql, parametry)
        return kursor.rowcount


def zaktualizuj(db, tabela: str, id_: int, zmiany: dict) -> int:
    """Częściowa aktualizacja (PATCH). Nazwy kolumn pochodzą ze schematów, nie od klienta."""
    if not zmiany:
        raise HTTPException(status_code=400, detail="Nie podano żadnych pól do zmiany.")
    ustaw = ", ".join(f"{kolumna} = %s" for kolumna in zmiany)
    return wykonaj(db, f"UPDATE {tabela} SET {ustaw} WHERE id = %s", [*zmiany.values(), id_])


def pobierz_lub_404(db, tabela: str, id_: int, opis: str) -> dict:
    wiersz = jeden(db, f"SELECT * FROM {tabela} WHERE id = %s", (id_,))
    if wiersz is None:
        raise HTTPException(status_code=404, detail=f"Nie znaleziono: {opis} o id {id_}.")
    return wiersz


def aktywny_lub_blad(db, tabela: str, id_: int, opis: str) -> dict:
    wiersz = pobierz_lub_404(db, tabela, id_, opis)
    if not wiersz["is_active"]:
        raise HTTPException(
            status_code=400,
            detail=f"Nie można użyć nieaktywnego rekordu: {opis} o id {id_}.",
        )
    return wiersz


KOMUNIKATY_OGRANICZEN = {
    "uq_rola_nazwa": "Rola o tej nazwie już istnieje.",
    "uq_uzytkownik_login": "Ten login jest już zajęty.",
    "uq_uzytkownik_email": "Ten adres e-mail jest już używany przez inne konto.",
    "uq_kategoria_nazwa": "Kategoria o tej nazwie już istnieje.",
    "uq_material_nazwa": "Materiał o tej nazwie już istnieje.",
    "uq_drukarka_nazwa": "Drukarka o tej nazwie już istnieje.",
    "uq_marka_nazwa": "Marka o tej nazwie już istnieje.",
    "uq_model_pojazdu_nazwa": "Ta marka ma już model o tej nazwie.",
    "uq_generacja_oznaczenie": "Ten model ma już generację o tym oznaczeniu.",
    "uq_wersja_pliku_numer": "Wersja o tym numerze już istnieje. Spróbuj ponownie.",
    "uq_wersja_pliku_aktualna": "Część może mieć tylko jedną aktualną wersję pliku.",
    "uq_profil_druku_czesc_mat": "Ta część ma już zalecenia dla tego materiału.",
    "uq_weryfikacja_wersji_wersja": "Ta wersja pliku została już zweryfikowana.",
    "PRIMARY": "Taki rekord już istnieje.",

    "fk_uzytkownik_rola": "Wybrana rola nie istnieje.",
    "fk_model_pojazdu_marka": "Wybrana marka nie istnieje.",
    "fk_generacja_model": "Wybrany model pojazdu nie istnieje.",
    "fk_czesc_kategoria": "Wybrana kategoria nie istnieje.",
    "fk_czesc_generacja_generacja": "Wybrana generacja pojazdu nie istnieje.",
    "fk_czesc_generacja_czesc": "Wybrana część nie istnieje.",
    "fk_wersja_pliku_czesc": "Wybrana część nie istnieje.",
    "fk_profil_druku_material": "Wybrany materiał nie istnieje.",
    "fk_wydruk_wersja": "Wybrana wersja pliku nie istnieje.",
    "fk_wydruk_material": "Wybrany materiał nie istnieje.",
    "fk_wydruk_drukarka": "Wybrana drukarka nie istnieje.",

    "chk_uzytkownik_login": "Login musi mieć co najmniej 3 znaki.",
    "chk_uzytkownik_email": "Niepoprawny adres e-mail.",
    "chk_kategoria_nazwa": "Nazwa nie może być pusta.",
    "chk_material_nazwa": "Nazwa nie może być pusta.",
    "chk_marka_nazwa": "Nazwa nie może być pusta.",
    "chk_czesc_nazwa": "Nazwa nie może być pusta.",
    "chk_generacja_rok_od": "Rok początku produkcji musi być z zakresu 1900–2100.",
    "chk_generacja_lata": "Rok końca produkcji nie może być wcześniejszy niż rok początku.",
    "chk_wersja_pliku_numer": "Numer wersji musi być większy od zera.",
    "chk_wersja_pliku_format": "Dozwolone formaty pliku to STL i 3MF.",
    "chk_profil_druku_dysza": "Temperatura dyszy musi być z zakresu 150–350 °C.",
    "chk_profil_druku_stol": "Temperatura stołu musi być z zakresu 0–150 °C.",
    "chk_profil_druku_warstwa": "Wysokość warstwy musi być z zakresu 0,05–1,00 mm.",
    "chk_profil_druku_wypelnienie": "Wypełnienie musi być z zakresu 0–100 %.",
    "chk_profil_druku_nawiew": "Nawiew musi być z zakresu 0–100 %.",
    "chk_wydruk_wynik": "Wynik wydruku może mieć wartość 'udany' albo 'nieudany'.",
}

_WZORCE_NAZWY_OGRANICZENIA = [
    r"for key '(?:[\w]+\.)?(\w+)'",  # Duplicate entry 'PLA' for key 'material.uq_material_nazwa'
    r"CONSTRAINT `(\w+)`",           # ... CONSTRAINT `fk_czesc_kategoria` FOREIGN KEY ...
    r"Check constraint '(\w+)'",     # Check constraint 'chk_profil_druku_dysza' is violated.
]

_BRAK_POLACZENIA = {
    ER.ACCESS_DENIED_ERROR,
    ER.BAD_DB_ERROR,
    CR.CR_CONN_HOST_ERROR,
    CR.CR_SERVER_GONE_ERROR,
    CR.CR_SERVER_LOST,
}


def _nazwa_ograniczenia(tekst: str) -> Optional[str]:
    for wzorzec in _WZORCE_NAZWY_OGRANICZENIA:
        dopasowanie = re.search(wzorzec, tekst)
        if dopasowanie:
            return dopasowanie.group(1)
    return None


def przetlumacz_blad_bazy(blad: pymysql.MySQLError) -> tuple[int, str]:
    """Zwraca (status HTTP, komunikat) dla błędu MySQL."""
    kod = blad.args[0] if blad.args else None
    tekst = str(blad.args[1]) if len(blad.args) > 1 else str(blad)
    komunikat = KOMUNIKATY_OGRANICZEN.get(_nazwa_ograniczenia(tekst) or "")

    if kod == ER.DUP_ENTRY:
        return 409, komunikat or "Taki rekord już istnieje."
    if kod == ER.NO_REFERENCED_ROW_2:
        return 400, komunikat or "Wskazany powiązany rekord nie istnieje."
    if kod == ER.ROW_IS_REFERENCED_2:
        return 409, "Nie można usunąć rekordu, bo korzystają z niego inne dane. Użyj dezaktywacji."
    if kod == ER_CHECK_CONSTRAINT_VIOLATED:
        return 422, komunikat or "Wartość nie spełnia warunku zapisanego w bazie."
    if kod == ER.BAD_NULL_ERROR:
        return 422, "Brakuje wymaganej wartości."
    if kod == ER.DATA_TOO_LONG:
        return 422, "Podany tekst jest za długi."
    if kod == ER_SIGNAL_EXCEPTION:
        return 400, tekst
    if kod in _BRAK_POLACZENIA:
        return 503, "Brak połączenia z bazą danych. Sprawdź, czy MySQL działa i czy dane w .env są poprawne."
    return 500, "Nieoczekiwany błąd bazy danych."

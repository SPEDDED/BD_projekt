"""
Tworzy bazę danych od zera: uruchamia sql/01_struktura.sql
i sql/02_dane_przykladowe.sql.

Uruchomienie (w katalogu backend):
    python -m narzedzia.utworz_baze

UWAGA: skrypt usuwa istniejącą bazę o nazwie z pliku .env (DB_NAME)
i tworzy ją od nowa z przykładowymi danymi.

To samo można zrobić ręcznie w MySQL Workbench (File -> Open SQL Script).
"""
import sys

import pymysql

from app import config

SKRYPTY = [
    config.KATALOG_BACKENDU / "sql" / "01_struktura.sql",
    config.KATALOG_BACKENDU / "sql" / "02_dane_przykladowe.sql",
]

# Nazwa bazy wpisana w skryptach SQL; podmieniamy ją na DB_NAME z .env,
# żeby testy mogły działać na osobnej bazie i nie ruszać danych do prezentacji.
NAZWA_W_SKRYPTACH = "katalog_modeli_3d"


def usun_komentarz(linia: str) -> str:
    """Usuwa komentarz "-- ..." z końca linii (ale nie wewnątrz tekstu w '...')."""
    w_cudzyslowie = False
    for i, znak in enumerate(linia):
        if znak == "'":
            w_cudzyslowie = not w_cudzyslowie
        elif linia.startswith("--", i) and not w_cudzyslowie:
            return linia[:i].rstrip()
    return linia.rstrip()


def podziel_na_polecenia(tekst: str) -> list[str]:
    """
    Dzieli skrypt SQL na pojedyncze polecenia.

    Workbench rozumie polecenie DELIMITER (zmiana znaku końca polecenia,
    potrzebna przy procedurach), ale biblioteka pymysql już nie - dlatego
    robimy to sami: domyślnie polecenia kończą się ";", po "DELIMITER //"
    kończą się "//".
    """
    polecenia = []
    bufor = []
    separator = ";"
    for linia in tekst.splitlines():
        linia = usun_komentarz(linia)
        czysta = linia.strip()
        if czysta.upper().startswith("DELIMITER"):
            separator = czysta.split()[1]
            continue
        if not czysta:
            continue
        bufor.append(linia)
        if czysta.endswith(separator):
            polecenie = "\n".join(bufor).strip()
            polecenie = polecenie[: -len(separator)].strip()
            if polecenie:
                polecenia.append(polecenie)
            bufor = []
    return polecenia


def utworz_baze(nazwa_bazy: str = config.DB_NAME) -> None:
    polaczenie = pymysql.connect(
        host=config.DB_HOST,
        port=config.DB_PORT,
        user=config.DB_USER,
        password=config.DB_PASSWORD,
        charset="utf8mb4",
        autocommit=True,
    )
    try:
        with polaczenie.cursor() as kursor:
            for skrypt in SKRYPTY:
                tekst = skrypt.read_text(encoding="utf-8")
                tekst = tekst.replace(NAZWA_W_SKRYPTACH, nazwa_bazy)
                for polecenie in podziel_na_polecenia(tekst):
                    kursor.execute(polecenie)
    finally:
        polaczenie.close()


if __name__ == "__main__":
    print(f"Tworzę bazę '{config.DB_NAME}' na {config.DB_HOST}:{config.DB_PORT} ...")
    try:
        utworz_baze()
    except pymysql.err.OperationalError as blad:
        print("Nie udało się połączyć z MySQL. Sprawdź dane w pliku .env.")
        print("Szczegóły:", blad)
        sys.exit(1)
    print("Gotowe: tabele, widok, procedura i przykładowe dane są w bazie.")

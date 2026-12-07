"""
Tworzy bazę od nowa ze skryptów sql/ (istniejąca baza DB_NAME jest usuwana).

    python -m narzedzia.utworz_baze
"""
import sys

import pymysql

from app import config

SKRYPTY = [
    config.KATALOG_BACKENDU / "sql" / "01_struktura.sql",
    config.KATALOG_BACKENDU / "sql" / "02_dane_przykladowe.sql",
]

# podmieniana na docelową nazwę (testy używają osobnej bazy)
NAZWA_W_SKRYPTACH = "katalog_modeli_3d"


def usun_komentarz(linia: str) -> str:
    """Obcina komentarz `--` z końca linii (poza literałami tekstowymi)."""
    w_cudzyslowie = False
    for i, znak in enumerate(linia):
        if znak == "'":
            w_cudzyslowie = not w_cudzyslowie
        elif linia.startswith("--", i) and not w_cudzyslowie:
            return linia[:i].rstrip()
    return linia.rstrip()


def podziel_na_polecenia(tekst: str) -> list[str]:
    """Dzieli skrypt na polecenia z obsługą DELIMITER (niedostępnego w pymysql)."""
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
    print(f"Tworzenie bazy {config.DB_NAME} ({config.DB_HOST}:{config.DB_PORT})...")
    try:
        utworz_baze()
    except pymysql.err.OperationalError as blad:
        print(f"Błąd połączenia z MySQL: {blad}", file=sys.stderr)
        sys.exit(1)
    print("Baza utworzona.")

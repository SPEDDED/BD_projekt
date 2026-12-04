"""
Zapisywanie i wydawanie plików modeli 3D.

Pliki leżą na dysku serwera w katalogu config.KATALOG_PLIKOW,
a w bazie (wersja_pliku.sciezka_pliku) jest tylko ścieżka względna,
np. "czesc_1/3f2a9c....stl".
"""
import re
import struct
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

from app import config

FORMATY_MODELI = {".stl": "STL", ".3mf": "3MF"}
TYPY_MIME = {"STL": "model/stl", "3MF": "model/3mf"}
_BLOK = 1024 * 1024   # zapis po 1 MB, żeby nie trzymać całego pliku w pamięci


def sprawdz_rozszerzenie(plik: UploadFile) -> str:
    """Zwraca format pliku (STL / 3MF) albo błąd 422."""
    rozszerzenie = Path(plik.filename or "").suffix.lower()
    if rozszerzenie not in FORMATY_MODELI:
        raise HTTPException(status_code=422, detail="Dozwolone są tylko pliki modeli STL i 3MF.")
    return FORMATY_MODELI[rozszerzenie]


def _zawartosc_zgodna(format_pliku: str, poczatek: bytes, rozmiar: int) -> bool:
    """Proste sprawdzenie, czy w środku jest naprawdę STL / 3MF, a nie np. zdjęcie."""
    if format_pliku == "3MF":
        return poczatek.startswith(b"PK\x03\x04")          # 3MF to archiwum ZIP
    # STL tekstowy zaczyna się od słowa "solid"
    if poczatek.lstrip().lower().startswith(b"solid"):
        return True
    # STL binarny: 80 bajtów nagłówka + liczba trójkątów + 50 bajtów na trójkąt
    if len(poczatek) >= 84:
        liczba_trojkatow = struct.unpack("<I", poczatek[80:84])[0]
        return rozmiar == 84 + 50 * liczba_trojkatow
    return False


def zapisz_plik_modelu(plik: UploadFile, czesc_id: int) -> tuple[str, str]:
    """
    Sprawdza plik i zapisuje go na dysku.
    Zwraca (ścieżka względna do zapisania w bazie, format pliku).
    """
    format_pliku = sprawdz_rozszerzenie(plik)
    maks_bajtow = config.MAKS_ROZMIAR_MODELU_MB * 1024 * 1024

    katalog = config.KATALOG_PLIKOW / f"czesc_{czesc_id}"
    katalog.mkdir(parents=True, exist_ok=True)
    # losowa nazwa - plik od użytkownika nie może nadpisać innego pliku
    nazwa = f"{uuid.uuid4().hex}.{format_pliku.lower()}"
    sciezka = katalog / nazwa

    rozmiar = 0
    poczatek = b""
    try:
        with open(sciezka, "wb") as cel:
            while blok := plik.file.read(_BLOK):
                rozmiar += len(blok)
                if rozmiar > maks_bajtow:
                    raise HTTPException(
                        status_code=413,
                        detail=f"Plik jest za duży (maksimum {config.MAKS_ROZMIAR_MODELU_MB} MB).",
                    )
                if len(poczatek) < 84:
                    poczatek += blok[: 84 - len(poczatek)]
                cel.write(blok)
        if rozmiar == 0:
            raise HTTPException(status_code=422, detail="Plik jest pusty.")
        if not _zawartosc_zgodna(format_pliku, poczatek, rozmiar):
            raise HTTPException(
                status_code=422,
                detail=f"Zawartość pliku nie wygląda na prawidłowy plik {format_pliku}.",
            )
    except Exception:
        sciezka.unlink(missing_ok=True)   # nie zostawiamy na dysku odrzuconego pliku
        raise

    return f"czesc_{czesc_id}/{nazwa}", format_pliku


def usun_plik(sciezka_wzgledna: Optional[str]) -> None:
    """Usuwa plik, jeśli zapis do bazy się nie udał (sprzątanie po błędzie)."""
    if sciezka_wzgledna:
        (config.KATALOG_PLIKOW / sciezka_wzgledna).unlink(missing_ok=True)


def sciezka_do_wydania(sciezka_wzgledna: str) -> Path:
    """
    Zamienia ścieżkę z bazy na pełną ścieżkę na dysku.
    Pilnuje, żeby nie dało się wyjść poza katalog plików (np. "../../hasla.txt").
    """
    pelna = (config.KATALOG_PLIKOW / sciezka_wzgledna).resolve()
    if config.KATALOG_PLIKOW not in pelna.parents:
        raise HTTPException(status_code=400, detail="Niepoprawna ścieżka pliku.")
    if not pelna.is_file():
        raise HTTPException(status_code=404, detail="Plik tej wersji nie istnieje na dysku serwera.")
    return pelna


def nazwa_do_pobrania(nazwa_czesci: str, numer_wersji: int, format_pliku: str) -> str:
    """Np. 'Klips tapicerki drzwi', 2, 'STL' -> 'Klips_tapicerki_drzwi_v2.stl'."""
    baza_nazwy = re.sub(r"[^\w]+", "_", nazwa_czesci).strip("_") or "model"
    return f"{baza_nazwy}_v{numer_wersji}.{format_pliku.lower()}"

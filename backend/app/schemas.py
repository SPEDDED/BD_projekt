"""
Schematy danych (Pydantic) - opis, jak muszą wyglądać dane przychodzące
do serwera i co z niego wychodzi.

To jest PIERWSZA linia walidacji: FastAPI sprawdza dane, zanim dotkniemy
bazy. Błędne dane kończą się odpowiedzią 422 z listą błędów po polsku
(patrz walidacja.py). Zakresy liczb i długości tekstów są takie same jak
ograniczenia CHECK i rozmiary kolumn w bazie - baza jest DRUGĄ linią.

Konwencja dla zmian (PATCH):
    pole nieprzesłane       -> bez zmian
    pole wymagane = null    -> błąd 422 (np. nazwa nie może zniknąć)
Dlatego w modelach "...Zmiana" pola wymagane mają typ np. str z domyślną
wartością None - brak pola jest dozwolony, ale jawne null już nie.
"""
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Schemat(BaseModel):
    # usuwa spacje z początku i końca tekstów; odrzuca nieznane pola
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


WZORZEC_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
WZORZEC_LOGINU = r"^[a-z0-9._-]+$"


# ---------------------------------------------------------------------------
#  Logowanie i użytkownicy
# ---------------------------------------------------------------------------

class UzytkownikInfo(BaseModel):
    id: int
    login: str
    imie: str
    nazwisko: str
    email: Optional[str] = None
    rola: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    uzytkownik: UzytkownikInfo


class UzytkownikNowy(Schemat):
    login: str = Field(min_length=3, max_length=50, pattern=WZORZEC_LOGINU,
                       description="Małe litery, cyfry oraz . _ -")
    haslo: str = Field(min_length=8, max_length=72)
    imie: str = Field(min_length=1, max_length=50)
    nazwisko: str = Field(min_length=1, max_length=80)
    email: Optional[str] = Field(None, max_length=120, pattern=WZORZEC_EMAIL)
    rola_id: int = Field(gt=0)

    model_config = ConfigDict(json_schema_extra={"example": {
        "login": "kzielony", "haslo": "bezpieczne123", "imie": "Karol",
        "nazwisko": "Zielony", "email": "karol.zielony@firma.pl", "rola_id": 1,
    }})


class UzytkownikZmiana(Schemat):
    imie: str = Field(None, min_length=1, max_length=50)
    nazwisko: str = Field(None, min_length=1, max_length=80)
    email: Optional[str] = Field(None, max_length=120, pattern=WZORZEC_EMAIL)
    rola_id: int = Field(None, gt=0)
    haslo: str = Field(None, min_length=8, max_length=72, description="Nowe hasło")
    is_active: bool = None


# ---------------------------------------------------------------------------
#  Słowniki: kategoria, materiał, drukarka, marka
# ---------------------------------------------------------------------------

class KategoriaNowa(Schemat):
    nazwa: str = Field(min_length=1, max_length=80)
    opis: Optional[str] = Field(None, max_length=500)


class KategoriaZmiana(Schemat):
    nazwa: str = Field(None, min_length=1, max_length=80)
    opis: Optional[str] = Field(None, max_length=500)
    is_active: bool = None


class MaterialNowy(Schemat):
    nazwa: str = Field(min_length=1, max_length=50)
    opis: Optional[str] = Field(None, max_length=500)


class MaterialZmiana(Schemat):
    nazwa: str = Field(None, min_length=1, max_length=50)
    opis: Optional[str] = Field(None, max_length=500)
    is_active: bool = None


class DrukarkaNowa(Schemat):
    nazwa: str = Field(min_length=1, max_length=80)
    model_urzadzenia: Optional[str] = Field(None, max_length=120)


class DrukarkaZmiana(Schemat):
    nazwa: str = Field(None, min_length=1, max_length=80)
    model_urzadzenia: Optional[str] = Field(None, max_length=120)
    is_active: bool = None


class MarkaNowa(Schemat):
    nazwa: str = Field(min_length=1, max_length=60)


class MarkaZmiana(Schemat):
    nazwa: str = Field(None, min_length=1, max_length=60)
    is_active: bool = None


# ---------------------------------------------------------------------------
#  Pojazdy: model i generacja
# ---------------------------------------------------------------------------

class ModelPojazduNowy(Schemat):
    marka_id: int = Field(gt=0)
    nazwa: str = Field(min_length=1, max_length=60)


class ModelPojazduZmiana(Schemat):
    marka_id: int = Field(None, gt=0)
    nazwa: str = Field(None, min_length=1, max_length=60)
    is_active: bool = None


class GeneracjaNowa(Schemat):
    model_pojazdu_id: int = Field(gt=0)
    oznaczenie: str = Field(min_length=1, max_length=30, examples=["V"])
    rok_od: int = Field(ge=1900, le=2100, examples=[2003])
    rok_do: Optional[int] = Field(None, ge=1900, le=2100, examples=[2008],
                                  description="Puste, jeśli model jest nadal produkowany")

    @model_validator(mode="after")
    def sprawdz_lata(self):
        if self.rok_do is not None and self.rok_do < self.rok_od:
            raise ValueError("Rok końca produkcji nie może być wcześniejszy niż rok początku.")
        return self


class GeneracjaZmiana(Schemat):
    oznaczenie: str = Field(None, min_length=1, max_length=30)
    rok_od: int = Field(None, ge=1900, le=2100)
    rok_do: Optional[int] = Field(None, ge=1900, le=2100)
    is_active: bool = None


# ---------------------------------------------------------------------------
#  Katalog części
# ---------------------------------------------------------------------------

class CzescZmiana(Schemat):
    nazwa: str = Field(None, min_length=1, max_length=150)
    opis: Optional[str] = Field(None, max_length=2000)
    kategoria_id: int = Field(None, gt=0)
    is_active: bool = None


class PojazdyCzesci(Schemat):
    generacje: list[int] = Field(max_length=200, description="Pełna lista id generacji pojazdów",
                                 examples=[[1, 2, 3]])

    @field_validator("generacje")
    @classmethod
    def bez_powtorzen(cls, wartosc: list[int]) -> list[int]:
        if any(g <= 0 for g in wartosc):
            raise ValueError("Id generacji musi być większe od zera.")
        return list(dict.fromkeys(wartosc))   # usuwa powtórzenia, zachowuje kolejność


class ZaleceniaDruku(Schemat):
    """Ustawienia druku - zakresy jak w ograniczeniach CHECK tabeli profil_druku."""
    temp_dyszy: int = Field(ge=150, le=350, description="°C", examples=[240])
    temp_stolu: int = Field(ge=0, le=150, description="°C", examples=[80])
    wysokosc_warstwy: Decimal = Field(ge=Decimal("0.05"), le=Decimal("1.00"), decimal_places=2,
                                      description="mm", examples=[0.2])
    wypelnienie: int = Field(ge=0, le=100, description="%", examples=[40])
    nawiew: int = Field(ge=0, le=100, description="%", examples=[50])
    uwagi: Optional[str] = Field(None, max_length=1000)


class ZaleceniaDrukuZMaterialem(ZaleceniaDruku):
    """To samo + materiał; używane przy dodawaniu nowego modelu."""
    material_id: int = Field(gt=0)


# ---------------------------------------------------------------------------
#  Wydruki i weryfikacja
# ---------------------------------------------------------------------------

class WydrukNowy(Schemat):
    wersja_pliku_id: int = Field(gt=0)
    material_id: int = Field(gt=0)
    drukarka_id: int = Field(gt=0)
    wynik: Literal["udany", "nieudany"]
    data_wydruku: Optional[datetime] = Field(None, description="Domyślnie: teraz")
    uwagi: Optional[str] = Field(None, max_length=1000)

    @field_validator("data_wydruku")
    @classmethod
    def nie_z_przyszlosci(cls, wartosc: Optional[datetime]) -> Optional[datetime]:
        if wartosc is None:
            return None
        if wartosc.tzinfo is not None:           # data ze strefą czasową -> czas lokalny
            wartosc = wartosc.astimezone().replace(tzinfo=None)
        if wartosc > datetime.now() + timedelta(minutes=5):
            raise ValueError("Data wydruku nie może być z przyszłości.")
        return wartosc

    model_config = ConfigDict(json_schema_extra={"example": {
        "wersja_pliku_id": 2, "material_id": 2, "drukarka_id": 1,
        "wynik": "udany", "uwagi": "Bez problemów",
    }})


class WeryfikacjaNowa(Schemat):
    uwagi: Optional[str] = Field(None, max_length=1000, examples=["Pasuje bez poprawek"])


# ---------------------------------------------------------------------------
#  Odpowiedzi (pokazywane w dokumentacji Swagger)
# ---------------------------------------------------------------------------

class Komunikat(BaseModel):
    komunikat: str


class Blad(BaseModel):
    detail: str = Field(examples=["Opis błędu po polsku"])


class PozycjaKatalogu(BaseModel):
    czesc_id: int
    czesc: str
    kategoria_id: int
    kategoria: str
    wersja_id: int
    aktualna_wersja: int
    sprawdzona: bool
    zalecane_materialy: Optional[str] = None


class WynikWyszukiwania(BaseModel):
    liczba_wynikow: int
    wyniki: list[PozycjaKatalogu]


class PozycjaRankingu(BaseModel):
    czesc_id: int
    czesc: str
    wydruki: int
    nieudane: int
    procent_nieudanych: float

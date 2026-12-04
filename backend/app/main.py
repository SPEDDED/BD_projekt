"""
Punkt startowy backendu.

Uruchomienie (w katalogu backend):
    uvicorn app.main:app --reload

Dokumentacja Swagger:  http://127.0.0.1:8000/docs
"""
import logging

import pymysql
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse

from app import config
from app.database import baza, jeden, przetlumacz_blad_bazy
from app.routers import auth, czesci, pojazdy, raporty, slowniki, uzytkownicy, wersje, wydruki
from app.schemas import Blad
from app.walidacja import obsluz_blad_walidacji

log = logging.getLogger("katalog")

OPIS = """
Backend katalogu modeli 3D części samochodowych dla firmy zajmującej się drukiem 3D.

**Jak testować w Swaggerze**
1. Kliknij **Authorize** (kłódka w prawym górnym rogu).
2. Wpisz login i hasło jednego z kont testowych i kliknij *Authorize*.
3. Rozwiń dowolną operację -> *Try it out* -> *Execute*.

| Login | Rola | Hasło |
|---|---|---|
| anowak | Operator druku | haslo123 |
| jkowalski | Projektant | haslo123 |
| mzielinska | Administrator | haslo123 |

**Operacje z etapu 2:**
operacja 1 = `GET /czesci`, operacja 2 = `GET /raporty/wydruki`,
operacja 3 = `POST /czesci/{czesc_id}/wersje`.
"""

TAGI = [
    {"name": "Logowanie", "description": "Logowanie i dane zalogowanego użytkownika."},
    {"name": "Katalog części", "description": "Wyszukiwanie, szczegóły i zarządzanie modelami części."},
    {"name": "Wersje plików", "description": "Historia wersji, nowe wersje, pobieranie plików, weryfikacja."},
    {"name": "Wydruki", "description": "Rejestr wykonanych wydruków."},
    {"name": "Zestawienia", "description": "Ranking wydruków i zawartość katalogu."},
    {"name": "Pojazdy", "description": "Marki, modele i generacje pojazdów."},
    {"name": "Słowniki", "description": "Kategorie, materiały i drukarki."},
    {"name": "Konta i role", "description": "Zarządzanie kontami pracowników (administrator)."},
    {"name": "System", "description": "Sprawdzenie działania serwera i bazy."},
]

app = FastAPI(
    title="Katalog modeli 3D – API",
    version="1.0.0",
    description=OPIS,
    openapi_tags=TAGI,
    swagger_ui_parameters={
        "persistAuthorization": True,   # token nie znika po odświeżeniu strony
        "docExpansion": "none",         # operacje zwinięte - lepszy przegląd
        "defaultModelsExpandDepth": 0,
    },
)

# Frontend (etap 4) będzie działał pod innym adresem - pozwalamy mu łączyć się z API
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
#  Obsługa błędów - zawsze odpowiedź JSON z polem "detail" po polsku
# ---------------------------------------------------------------------------

app.add_exception_handler(RequestValidationError, obsluz_blad_walidacji)


@app.exception_handler(pymysql.MySQLError)
async def obsluz_blad_bazy(request: Request, blad: pymysql.MySQLError) -> JSONResponse:
    status, komunikat = przetlumacz_blad_bazy(blad)
    if status >= 500:
        log.error("Błąd bazy przy %s %s: %s", request.method, request.url.path, blad)
    return JSONResponse(status_code=status, content={"detail": komunikat})


# ---------------------------------------------------------------------------
#  Adresy
# ---------------------------------------------------------------------------

# Błędy wspólne dla wszystkich adresów wymagających zalogowania (opis w Swaggerze)
BLEDY_WSPOLNE = {
    401: {"model": Blad, "description": "Brak tokenu, zły token albo nieaktywne konto"},
    403: {"model": Blad, "description": "Rola użytkownika nie ma dostępu do tej operacji"},
    404: {"model": Blad, "description": "Wskazany rekord nie istnieje"},
}

app.include_router(auth.router)
for router in (czesci.router, wersje.router, wydruki.router, raporty.router, slowniki.marki,
               pojazdy.router, slowniki.kategorie, slowniki.materialy, slowniki.drukarki,
               uzytkownicy.router):
    app.include_router(router, responses=BLEDY_WSPOLNE)


# W dokumentacji pokazujemy nasz (polski) format błędu walidacji 422
_domyslne_openapi = app.openapi


def openapi_z_polskimi_bledami():
    if app.openapi_schema:
        return app.openapi_schema
    schemat = _domyslne_openapi()
    schematy = schemat["components"]["schemas"]
    schematy["HTTPValidationError"] = {
        "title": "BladWalidacji",
        "type": "object",
        "properties": {
            "detail": {"type": "string", "example": "Niepoprawne dane wejściowe."},
            "bledy": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "pole": {"type": "string", "example": "temp_dyszy"},
                        "komunikat": {"type": "string", "example": "Wartość musi być nie większa niż 350."},
                    },
                },
            },
        },
    }
    schematy.pop("ValidationError", None)
    return schemat


app.openapi = openapi_z_polskimi_bledami


@app.get("/", include_in_schema=False)
def start():
    return RedirectResponse(url="/docs")


@app.get("/zdrowie", tags=["System"], summary="Czy serwer i baza działają")
def zdrowie(db=Depends(baza)):
    jeden(db, "SELECT 1 AS ok")
    return {"serwer": "działa", "baza": "połączona"}

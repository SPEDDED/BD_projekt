"""
Zamiana błędów walidacji (FastAPI / Pydantic) na komunikaty po polsku.

Zamiast angielskiego "String should have at least 1 character" frontend
dostaje np.:
{
  "detail": "Niepoprawne dane wejściowe.",
  "bledy": [{"pole": "nazwa", "komunikat": "Tekst jest za krótki (minimum 1 znaków)."}]
}
"""
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

TLUMACZENIA = {
    "missing": "Pole jest wymagane.",
    "string_type": "Wymagany tekst.",
    "string_too_short": "Tekst jest za krótki (minimum {min_length} znaków).",
    "string_too_long": "Tekst jest za długi (maksimum {max_length} znaków).",
    "string_pattern_mismatch": "Niepoprawny format.",
    "int_type": "Wymagana liczba całkowita.",
    "int_parsing": "Wymagana liczba całkowita.",
    "int_from_float": "Wymagana liczba całkowita.",
    "float_parsing": "Wymagana liczba.",
    "decimal_parsing": "Wymagana liczba.",
    "decimal_type": "Wymagana liczba.",
    "decimal_max_places": "Za dużo miejsc po przecinku (maksimum {decimal_places}).",
    "greater_than": "Wartość musi być większa niż {gt}.",
    "greater_than_equal": "Wartość musi być nie mniejsza niż {ge}.",
    "less_than": "Wartość musi być mniejsza niż {lt}.",
    "less_than_equal": "Wartość musi być nie większa niż {le}.",
    "bool_type": "Wymagana wartość true albo false.",
    "bool_parsing": "Wymagana wartość true albo false.",
    "literal_error": "Dozwolone wartości: {expected}.",
    "extra_forbidden": "Nieznane pole.",
    "datetime_parsing": "Niepoprawna data i godzina (format RRRR-MM-DDTGG:MM).",
    "datetime_from_date_parsing": "Niepoprawna data i godzina (format RRRR-MM-DDTGG:MM).",
    "datetime_type": "Niepoprawna data i godzina (format RRRR-MM-DDTGG:MM).",
    "date_parsing": "Niepoprawna data (format RRRR-MM-DD).",
    "date_from_datetime_parsing": "Niepoprawna data (format RRRR-MM-DD).",
    "json_invalid": "Niepoprawny format JSON.",
    "json_type": "Niepoprawny format JSON.",
    "list_type": "Wymagana lista.",
    "too_long": "Za dużo elementów (maksimum {max_length}).",
    "model_attributes_type": "Niepoprawny format danych.",
    "dict_type": "Niepoprawny format danych.",
}

# Te części "adresu" pola nie są ciekawe dla użytkownika (body.nazwa -> nazwa)
_POMIJANE = {"body", "query", "path", "form"}


def przetlumacz_blad(blad: dict) -> dict:
    typ = blad.get("type", "")
    kontekst = blad.get("ctx") or {}
    if typ == "value_error":
        # nasze własne walidatory (ValueError) - komunikat już jest po polsku
        komunikat = str(blad.get("msg", "")).removeprefix("Value error, ")
    elif typ in TLUMACZENIA:
        try:
            komunikat = TLUMACZENIA[typ].format(**{k: str(v) for k, v in kontekst.items()})
        except (KeyError, IndexError):
            komunikat = TLUMACZENIA[typ]
    else:
        komunikat = "Niepoprawna wartość."
    pole = ".".join(str(c) for c in blad.get("loc", ()) if c not in _POMIJANE)
    return {"pole": pole or "(dane)", "komunikat": komunikat}


async def obsluz_blad_walidacji(request: Request, wyjatek: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Niepoprawne dane wejściowe.",
            "bledy": [przetlumacz_blad(b) for b in wyjatek.errors()],
        },
    )

"""Konfiguracja aplikacji wczytywana z pliku .env."""
import os
from pathlib import Path

from dotenv import load_dotenv

KATALOG_BACKENDU = Path(__file__).resolve().parent.parent

load_dotenv(KATALOG_BACKENDU / ".env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "katalog_modeli_3d")

SECRET_KEY = os.getenv("SECRET_KEY", "zmien-mnie-na-dlugi-losowy-ciag-znakow")
TOKEN_WAZNOSC_MINUT = int(os.getenv("TOKEN_WAZNOSC_MINUT", "480"))

KATALOG_PLIKOW = Path(os.getenv("KATALOG_PLIKOW", str(KATALOG_BACKENDU / "pliki"))).resolve()
MAKS_ROZMIAR_MODELU_MB = 100

CORS_ORIGINS = [
    adres.strip()
    for adres in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if adres.strip()
]

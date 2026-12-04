"""
Ustawienia aplikacji.

Wartości są czytane z pliku .env (wzór: .env.example), żeby hasło do bazy
i tajny klucz nie były wpisane w kodzie ani wysłane na GitHuba.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# Katalog "backend" (ten, w którym leży plik .env)
KATALOG_BACKENDU = Path(__file__).resolve().parent.parent

load_dotenv(KATALOG_BACKENDU / ".env")

# --- połączenie z bazą MySQL ---
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "katalog_modeli_3d")

# --- logowanie ---
# Tajny klucz, którym serwer podpisuje tokeny. Bez niego nie da się
# podrobić tokenu. W prawdziwej firmie: długi, losowy ciąg znaków.
SECRET_KEY = os.getenv("SECRET_KEY", "zmien-mnie-na-dlugi-losowy-ciag-znakow")
TOKEN_WAZNOSC_MINUT = int(os.getenv("TOKEN_WAZNOSC_MINUT", "480"))  # 8 godzin pracy

# --- pliki modeli i zdjęć ---
# Pliki nie są trzymane w bazie, tylko w tym katalogu na dysku serwera.
# W bazie zapisywana jest ścieżka względem tego katalogu, np. "czesc_1/v2.stl".
KATALOG_PLIKOW = Path(os.getenv("KATALOG_PLIKOW", str(KATALOG_BACKENDU / "pliki"))).resolve()
MAKS_ROZMIAR_MODELU_MB = 100  # wymaganie niefunkcjonalne WNF.03

# --- adresy frontendu, które mogą łączyć się z backendem (etap 4) ---
CORS_ORIGINS = [
    adres.strip()
    for adres in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if adres.strip()
]

"""
Wspólne ustawienia testów.

Testy działają na OSOBNEJ bazie "katalog_modeli_3d_testy" i w osobnym
katalogu plików, więc nie ruszają danych używanych do prezentacji.
Przed każdym testem baza jest tworzona od nowa z danymi przykładowymi.

Uruchomienie (w katalogu backend, przy działającym MySQL):
    pytest
"""
import os
import shutil
import tempfile
from pathlib import Path

import pytest

# Ustawienia muszą być ustawione PRZED zaimportowaniem aplikacji
KATALOG_TESTOWY = Path(tempfile.mkdtemp(prefix="katalog_testy_"))
os.environ["DB_NAME"] = "katalog_modeli_3d_testy"
os.environ["KATALOG_PLIKOW"] = str(KATALOG_TESTOWY)

from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.main import app  # noqa: E402
from narzedzia.utworz_baze import utworz_baze  # noqa: E402
from testy.pomocnicze import zaloguj  # noqa: E402

PRZYKLADOWE_PLIKI = config.KATALOG_BACKENDU / "pliki"


@pytest.fixture(autouse=True)
def swieza_baza():
    """Przed każdym testem: baza i pliki od nowa."""
    utworz_baze(os.environ["DB_NAME"])
    shutil.rmtree(KATALOG_TESTOWY, ignore_errors=True)
    shutil.copytree(PRZYKLADOWE_PLIKI, KATALOG_TESTOWY)
    yield


@pytest.fixture(scope="session")
def klient():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def operator(klient):
    return zaloguj(klient, "anowak")


@pytest.fixture
def projektant(klient):
    return zaloguj(klient, "jkowalski")


@pytest.fixture
def admin(klient):
    return zaloguj(klient, "mzielinska")

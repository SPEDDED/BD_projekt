"""
Uruchomienie backendu: środowisko .venv, plik .env, baza danych i serwer.

    python -m narzedzia.uruchom [--nowa-baza | --testy]

Przygotowanie .venv korzysta tylko z biblioteki standardowej; dalsze kroki
wykonuje interpreter z .venv.
"""
import argparse
import getpass
import hashlib
import os
import secrets
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import venv
import webbrowser
from pathlib import Path

KATALOG = Path(__file__).resolve().parent.parent
VENV = KATALOG / ".venv"
PYTHON_VENV = VENV / "Scripts" / "python.exe" if os.name == "nt" else VENV / "bin" / "python"
WYMAGANIA = KATALOG / "requirements.txt"
ZNACZNIK_INSTALACJI = VENV / "zainstalowane.txt"
PLIK_ENV = KATALOG / ".env"
WZOR_ENV = KATALOG / ".env.example"

HOST, PORT = "127.0.0.1", 8000
ADRES = f"http://{HOST}:{PORT}"
WERSJE_PYTHONA = ((3, 11), (3, 15))
HASLO_ZE_WZORU = "wpisz-haslo-do-mysql"
KLUCZ_ZE_WZORU = "zmien-mnie-na-dlugi-losowy-ciag-znakow"


def wypisz(tekst: str) -> None:
    print(tekst, flush=True)


def przerwij(tekst: str) -> None:
    print(f"Błąd: {tekst}", file=sys.stderr)
    sys.exit(1)


def wersja_obslugiwana(wersja) -> bool:
    return WERSJE_PYTHONA[0] <= tuple(wersja) <= WERSJE_PYTHONA[1]


def w_venv() -> bool:
    return Path(sys.prefix).resolve() == VENV.resolve()


def przygotuj_venv() -> None:
    if not PYTHON_VENV.exists():
        if not wersja_obslugiwana(sys.version_info[:2]):
            przerwij(f"wymagany Python 3.11-3.15, uruchomiono {sys.version_info[0]}.{sys.version_info[1]}.")
        wypisz("Tworzenie środowiska .venv...")
        venv.create(VENV, with_pip=True)
    else:
        wynik = subprocess.run(
            [str(PYTHON_VENV), "-c", "import sys; print(*sys.version_info[:2])"],
            capture_output=True, text=True,
        ).stdout.split()
        if len(wynik) != 2 or not wersja_obslugiwana(tuple(map(int, wynik))):
            przerwij(f"nieprawidłowe środowisko {VENV} - usuń katalog i uruchom ponownie.")

    skrot = hashlib.sha256(WYMAGANIA.read_bytes()).hexdigest()
    if ZNACZNIK_INSTALACJI.exists() and ZNACZNIK_INSTALACJI.read_text().strip() == skrot:
        return
    wypisz("Instalacja zależności...")
    kod = subprocess.call([
        str(PYTHON_VENV), "-m", "pip", "install", "-q", "--disable-pip-version-check",
        "-r", str(WYMAGANIA),
    ])
    if kod != 0:
        przerwij("instalacja zależności nie powiodła się.")
    ZNACZNIK_INSTALACJI.write_text(skrot)


def wartosc_env(tekst: str) -> str:
    return '"' + tekst.replace("\\", "\\\\").replace('"', '\\"') + '"'


def zapisz_env(zmiany: dict) -> None:
    zrodlo = PLIK_ENV if PLIK_ENV.exists() else WZOR_ENV
    linie = zrodlo.read_text(encoding="utf-8").splitlines()
    pozostale = dict(zmiany)
    for i, linia in enumerate(linie):
        klucz = linia.split("=", 1)[0].strip()
        if "=" in linia and not linia.lstrip().startswith("#") and klucz in pozostale:
            linie[i] = f"{klucz}={pozostale.pop(klucz)}"
    linie += [f"{klucz}={wartosc}" for klucz, wartosc in pozostale.items()]
    PLIK_ENV.write_text("\n".join(linie) + "\n", encoding="utf-8")


def blad_polaczenia(ustawienia: dict):
    """Kod błędu MySQL albo None, gdy połączenie działa."""
    import pymysql

    try:
        pymysql.connect(
            host=ustawienia.get("DB_HOST") or "127.0.0.1",
            port=int(ustawienia.get("DB_PORT") or 3306),
            user=ustawienia.get("DB_USER") or "root",
            password=ustawienia.get("DB_PASSWORD") or "",
            connect_timeout=5,
        ).close()
        return None
    except pymysql.err.OperationalError as blad:
        return blad.args[0] if blad.args else -1


def przygotuj_env() -> None:
    from dotenv import dotenv_values
    from pymysql.constants import CR, ER

    if not PLIK_ENV.exists():
        zapisz_env({"SECRET_KEY": secrets.token_urlsafe(48)})
    ustawienia = dotenv_values(PLIK_ENV)
    if ustawienia.get("SECRET_KEY") in (None, "", KLUCZ_ZE_WZORU):
        zapisz_env({"SECRET_KEY": secrets.token_urlsafe(48)})

    nowe_dane = ustawienia.get("DB_PASSWORD") in (None, "", HASLO_ZE_WZORU)
    while True:
        if nowe_dane:
            ustawienia["DB_USER"] = input("Użytkownik MySQL [root]: ").strip() or "root"
            ustawienia["DB_PASSWORD"] = getpass.getpass("Hasło MySQL: ")

        kod = blad_polaczenia(ustawienia)
        if kod is None:
            break
        if kod == ER.ACCESS_DENIED_ERROR:
            wypisz("Nieprawidłowy użytkownik lub hasło.")
            nowe_dane = True
        elif kod == CR.CR_CONN_HOST_ERROR:
            input("Brak połączenia z MySQL - uruchom usługę MySQL i naciśnij Enter.")
        else:
            przerwij(f"połączenie z MySQL nie powiodło się (kod {kod}).")

    if nowe_dane:
        zapisz_env({"DB_USER": ustawienia["DB_USER"], "DB_PASSWORD": wartosc_env(ustawienia["DB_PASSWORD"])})
        wypisz("Zapisano dane połączenia w .env.")


def stan_bazy() -> str:
    """'brak', 'nieaktualna' albo 'ok'."""
    import pymysql

    from app import config

    polaczenie = pymysql.connect(
        host=config.DB_HOST, port=config.DB_PORT, user=config.DB_USER, password=config.DB_PASSWORD,
    )
    try:
        with polaczenie.cursor() as kursor:
            kursor.execute("SHOW DATABASES LIKE %s", (config.DB_NAME,))
            if kursor.fetchone() is None:
                return "brak"
            kursor.execute(
                "SELECT COUNT(*) FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'v_katalog_czesci' AND COLUMN_NAME = 'wersja_id'",
                (config.DB_NAME,),
            )
            return "ok" if kursor.fetchone()[0] else "nieaktualna"
    finally:
        polaczenie.close()


def potwierdz(pytanie: str) -> bool:
    try:
        return input(f"{pytanie} [t/N] ").strip().lower() in ("t", "tak", "y")
    except EOFError:
        return False


def przygotuj_baze(od_nowa: bool) -> bool:
    from app import config
    from narzedzia.utworz_baze import utworz_baze

    stan = stan_bazy()
    if od_nowa:
        if stan != "brak" and not potwierdz(f"Baza {config.DB_NAME} zostanie utworzona od nowa. Kontynuować?"):
            return False
    elif stan == "ok":
        return True
    elif stan == "nieaktualna" and not potwierdz(
        f"Baza {config.DB_NAME} ma nieaktualną strukturę. Utworzyć ją od nowa?"
    ):
        przerwij("nieaktualna struktura bazy.")

    wypisz(f"Tworzenie bazy {config.DB_NAME}...")
    utworz_baze(config.DB_NAME)
    return True


def serwer_odpowiada() -> bool:
    try:
        with urllib.request.urlopen(f"{ADRES}/zdrowie", timeout=2) as odpowiedz:
            return odpowiedz.status == 200
    except OSError:
        return False


def port_zajety() -> bool:
    with socket.socket() as gniazdo:
        return gniazdo.connect_ex((HOST, PORT)) == 0


def otworz_dokumentacje() -> None:
    for _ in range(60):
        if serwer_odpowiada():
            webbrowser.open(f"{ADRES}/docs")
            return
        time.sleep(0.5)


def uruchom_serwer() -> None:
    if port_zajety():
        if serwer_odpowiada():
            wypisz(f"Serwer już działa: {ADRES}/docs")
            webbrowser.open(f"{ADRES}/docs")
            return
        przerwij(f"port {PORT} jest zajęty.")

    import uvicorn

    wypisz(f"Dokumentacja: {ADRES}/docs")
    threading.Thread(target=otworz_dokumentacje, daemon=True).start()
    uvicorn.run("app.main:app", host=HOST, port=PORT)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m narzedzia.uruchom",
                                     description="Uruchomienie backendu katalogu modeli 3D.")
    tryb = parser.add_mutually_exclusive_group()
    tryb.add_argument("--nowa-baza", action="store_true", help="utwórz bazę od nowa z danymi przykładowymi")
    tryb.add_argument("--testy", action="store_true", help="uruchom testy")
    argumenty = parser.parse_args()

    os.chdir(KATALOG)
    sys.path.insert(0, str(KATALOG))

    przygotuj_venv()
    if not w_venv():
        try:
            kod = subprocess.call([str(PYTHON_VENV), "-m", "narzedzia.uruchom", *sys.argv[1:]])
        except KeyboardInterrupt:
            kod = 0
        sys.exit(kod)

    try:
        przygotuj_env()
        if argumenty.testy:
            sys.exit(subprocess.call([sys.executable, "-m", "pytest"]))
        if argumenty.nowa_baza:
            if przygotuj_baze(od_nowa=True):
                wypisz("Baza utworzona.")
            return
        przygotuj_baze(od_nowa=False)
        uruchom_serwer()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()

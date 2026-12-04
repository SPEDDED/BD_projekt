"""
Uruchomienie backendu jednym poleceniem - korzystają z niego pliki
uruchom.bat, nowa_baza.bat i testy.bat (wystarczy kliknąć je dwa razy).

Co się dzieje po kolei:
  1. środowisko .venv i biblioteki - tworzone tylko za pierwszym razem
     (albo gdy zmieni się plik requirements.txt),
  2. plik .env - jeśli go nie ma, program pyta o hasło do MySQL,
     sprawdza je i sam zapisuje plik,
  3. baza danych - tworzona z przykładowymi danymi, jeśli jeszcze jej nie ma,
  4. serwer - startuje i otwiera Swaggera w przeglądarce.

Ręcznie (w katalogu backend):
    python -m narzedzia.uruchom               serwer
    python -m narzedzia.uruchom --nowa-baza   baza od nowa (dane przykładowe)
    python -m narzedzia.uruchom --testy       testy automatyczne

Kroki 1-2 korzystają tylko ze standardowej biblioteki Pythona, bo
na początku biblioteki projektu nie są jeszcze zainstalowane.
"""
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

KATALOG = Path(__file__).resolve().parent.parent  # katalog "backend"
VENV = KATALOG / ".venv"
PYTHON_VENV = VENV / "Scripts" / "python.exe" if os.name == "nt" else VENV / "bin" / "python"
WYMAGANIA = KATALOG / "requirements.txt"
ZNACZNIK_INSTALACJI = VENV / "zainstalowane.txt"
PLIK_ENV = KATALOG / ".env"
WZOR_ENV = KATALOG / ".env.example"

HOST, PORT = "127.0.0.1", 8000
ADRES = f"http://{HOST}:{PORT}"
WERSJE_PYTHONA = ((3, 11), (3, 15))  # najstarsza i najnowsza obsługiwana
HASLO_ZE_WZORU = "wpisz-haslo-do-mysql"
KLUCZ_ZE_WZORU = "zmien-mnie-na-dlugi-losowy-ciag-znakow"

# Kody błędów MySQL, które tłumaczymy na zwykłe komunikaty
MYSQL_ZLE_HASLO = 1045
MYSQL_NIE_DZIALA = 2003


def naglowek(tekst: str) -> None:
    print(f"\n=== {tekst} ===", flush=True)


def zakoncz_bledem(tekst: str) -> None:
    print(f"\n[BŁĄD] {tekst}")
    sys.exit(1)


def wersja_tekstem(wersja) -> str:
    return f"{wersja[0]}.{wersja[1]}"


def pasujaca_wersja(wersja) -> bool:
    return WERSJE_PYTHONA[0] <= tuple(wersja) <= WERSJE_PYTHONA[1]


# ============================================================================
#  1. Środowisko .venv i biblioteki
# ============================================================================

def jestem_w_srodowisku() -> bool:
    return Path(sys.prefix).resolve() == VENV.resolve()


def przygotuj_srodowisko() -> None:
    if not PYTHON_VENV.exists():
        if not pasujaca_wersja(sys.version_info[:2]):
            zakoncz_bledem(
                f"Ten Python ma wersję {wersja_tekstem(sys.version_info)}, "
                f"a projekt potrzebuje wersji od {wersja_tekstem(WERSJE_PYTHONA[0])} "
                f"do {wersja_tekstem(WERSJE_PYTHONA[1])}.\n"
                "Zainstaluj Pythona 3.13 ze strony python.org (zaznacz \"Add python.exe to PATH\")."
            )
        naglowek("Krok 1/4: tworzę środowisko .venv (tylko za pierwszym razem)")
        venv.create(VENV, with_pip=True)
    else:
        wersja = subprocess.run(
            [str(PYTHON_VENV), "-c", "import sys; print(*sys.version_info[:2])"],
            capture_output=True, text=True,
        ).stdout.split()
        if len(wersja) != 2 or not pasujaca_wersja(tuple(map(int, wersja))):
            zakoncz_bledem(
                "Folder .venv jest uszkodzony albo utworzony złą wersją Pythona.\n"
                f"Usuń folder {VENV} i uruchom program jeszcze raz."
            )

    # Biblioteki instalujemy, gdy jeszcze ich nie ma albo zmienił się requirements.txt
    skrot = hashlib.sha256(WYMAGANIA.read_bytes()).hexdigest()
    if ZNACZNIK_INSTALACJI.exists() and ZNACZNIK_INSTALACJI.read_text().strip() == skrot:
        return
    naglowek("Krok 1/4: instaluję biblioteki (około minuty, tylko za pierwszym razem)")
    print("Proszę czekać...", flush=True)
    wynik = subprocess.call([
        str(PYTHON_VENV), "-m", "pip", "install", "--disable-pip-version-check", "-q",
        "-r", str(WYMAGANIA),
    ])
    if wynik != 0:
        zakoncz_bledem("Nie udało się zainstalować bibliotek. Sprawdź internet i spróbuj jeszcze raz.")
    ZNACZNIK_INSTALACJI.write_text(skrot)


def uruchom_w_srodowisku() -> None:
    """Dalsze kroki potrzebują bibliotek, więc wykonuje je Python z .venv."""
    try:
        kod = subprocess.call([str(PYTHON_VENV), "-m", "narzedzia.uruchom", *sys.argv[1:]], cwd=KATALOG)
    except KeyboardInterrupt:
        kod = 0
    sys.exit(kod)


# ============================================================================
#  2. Plik .env (hasło do MySQL)
# ============================================================================

def wartosc_do_env(tekst: str) -> str:
    """Wartość w cudzysłowie - hasło może zawierać spacje, # albo cudzysłowy."""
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


def sprawdz_polaczenie(ustawienia: dict):
    """Zwraca None, gdy połączenie działa, w przeciwnym razie kod błędu MySQL."""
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

    if not PLIK_ENV.exists():
        naglowek("Krok 2/4: tworzę plik .env z ustawieniami")
        zapisz_env({"SECRET_KEY": secrets.token_urlsafe(48)})
    ustawienia = dotenv_values(PLIK_ENV)
    if ustawienia.get("SECRET_KEY") in (None, "", KLUCZ_ZE_WZORU):
        zapisz_env({"SECRET_KEY": secrets.token_urlsafe(48)})

    pytaj_o_haslo = ustawienia.get("DB_PASSWORD") in (None, "", HASLO_ZE_WZORU)
    while True:
        if pytaj_o_haslo:
            print("\nPodaj dane do MySQL - te same, którymi logujesz się w MySQL Workbench.")
            uzytkownik = input("Użytkownik [Enter = root]: ").strip() or "root"
            haslo = getpass.getpass("Hasło (podczas pisania znaki nie są widoczne): ")
            ustawienia["DB_USER"], ustawienia["DB_PASSWORD"] = uzytkownik, haslo

        blad = sprawdz_polaczenie(ustawienia)
        if blad is None:
            break
        if blad == MYSQL_ZLE_HASLO:
            print("\nMySQL nie przyjął tego użytkownika lub hasła. Spróbuj jeszcze raz.")
            pytaj_o_haslo = True
        elif blad == MYSQL_NIE_DZIALA:
            print(
                "\nMySQL nie działa na tym komputerze.\n"
                "Uruchom go: menu Start -> \"Usługi\" -> MySQL80 -> prawy przycisk -> Uruchom."
            )
            input("Gdy MySQL będzie działał, naciśnij Enter...")
        else:
            zakoncz_bledem(f"Nie udało się połączyć z MySQL (kod błędu {blad}).")

    if pytaj_o_haslo:  # zapisujemy dopiero sprawdzone dane
        zapisz_env({"DB_USER": ustawienia["DB_USER"], "DB_PASSWORD": wartosc_do_env(ustawienia["DB_PASSWORD"])})
        print("Połączenie z MySQL działa - zapisałem dane w pliku .env.")


# ============================================================================
#  3. Baza danych
# ============================================================================

def stan_bazy() -> str:
    """'brak', 'stara' (struktura z etapu 2) albo 'ok'."""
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
            # Kolumna wersja_id w widoku pojawiła się w etapie 3
            kursor.execute(
                "SELECT COUNT(*) FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'v_katalog_czesci' AND COLUMN_NAME = 'wersja_id'",
                (config.DB_NAME,),
            )
            return "ok" if kursor.fetchone()[0] else "stara"
    finally:
        polaczenie.close()


def potwierdz(pytanie: str) -> bool:
    try:
        odpowiedz = input(f"{pytanie} Wpisz T i naciśnij Enter, żeby potwierdzić: ")
    except EOFError:
        return False
    return odpowiedz.strip().lower() in ("t", "tak", "y")


def przygotuj_baze(od_nowa: bool) -> bool:
    """Zwraca False, gdy użytkownik anulował tworzenie bazy od nowa."""
    from app import config
    from narzedzia.utworz_baze import utworz_baze

    stan = stan_bazy()
    if od_nowa:
        if stan != "brak" and not potwierdz(
            f"\nBaza '{config.DB_NAME}' zostanie usunięta i utworzona od nowa z przykładowymi danymi."
        ):
            print("Anulowano - baza bez zmian.")
            return False
    elif stan == "ok":
        return True
    elif stan == "stara" and not potwierdz(
        f"\nBaza '{config.DB_NAME}' ma starą strukturę (z etapu 2) i backend nie będzie z nią działał.\n"
        "Utworzyć ją od nowa z przykładowymi danymi?"
    ):
        zakoncz_bledem("Bez nowej bazy serwer nie zadziała.")

    naglowek("Krok 3/4: tworzę bazę danych z przykładowymi danymi")
    utworz_baze(config.DB_NAME)
    print("Gotowe: tabele, widok, procedura i przykładowe dane są w bazie.")
    return True


# ============================================================================
#  4. Serwer
# ============================================================================

def serwer_odpowiada() -> bool:
    try:
        with urllib.request.urlopen(f"{ADRES}/zdrowie", timeout=2) as odpowiedz:
            return odpowiedz.status == 200
    except OSError:
        return False


def port_zajety() -> bool:
    with socket.socket() as gniazdo:
        return gniazdo.connect_ex((HOST, PORT)) == 0


def otworz_przegladarke_gdy_gotowy() -> None:
    for _ in range(60):
        if serwer_odpowiada():
            webbrowser.open(f"{ADRES}/docs")
            return
        time.sleep(0.5)


def uruchom_serwer() -> None:
    if port_zajety():
        if serwer_odpowiada():
            print(f"\nSerwer już działa (pewnie w innym oknie). Otwieram {ADRES}/docs")
            webbrowser.open(f"{ADRES}/docs")
            return
        zakoncz_bledem(f"Port {PORT} jest zajęty przez inny program. Zamknij go i spróbuj ponownie.")

    import uvicorn

    naglowek("Krok 4/4: uruchamiam serwer")
    print(f"Swagger:  {ADRES}/docs   (otworzy się sam w przeglądarce)")
    print("Konta:    anowak / jkowalski / mzielinska, hasło haslo123")
    print("Wyłączenie serwera: zamknij to okno albo naciśnij Ctrl + C.\n")
    threading.Thread(target=otworz_przegladarke_gdy_gotowy, daemon=True).start()
    uvicorn.run("app.main:app", host=HOST, port=PORT)


# ============================================================================

def main() -> None:
    os.chdir(KATALOG)
    sys.path.insert(0, str(KATALOG))
    argumenty = set(sys.argv[1:])

    przygotuj_srodowisko()
    if not jestem_w_srodowisku():
        uruchom_w_srodowisku()

    try:
        przygotuj_env()
        if "--testy" in argumenty:
            naglowek("Testy automatyczne (osobna baza katalog_modeli_3d_testy)")
            sys.exit(subprocess.call([sys.executable, "-m", "pytest"]))
        utworzona = przygotuj_baze(od_nowa="--nowa-baza" in argumenty)
        if "--nowa-baza" in argumenty:
            if utworzona:
                print("\nSerwer uruchomisz plikiem uruchom.bat.")
            return
        uruchom_serwer()
    except KeyboardInterrupt:
        print("\nZatrzymano.")


if __name__ == "__main__":
    main()

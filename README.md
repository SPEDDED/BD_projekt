# Katalog modeli 3D części samochodowych

Aplikacja bazodanowa dla firmy drukującej części samochodowe w technologii druku 3D.
System przechowuje modele 3D części, ich kolejne wersje, pojazdy, do których pasują,
zalecane ustawienia druku oraz rejestr wykonanych wydruków.

Projekt z kursu **Bazy danych** (Politechnika Wrocławska, prowadzący: mgr inż. Michał Jaroszczuk).
Autorzy: Michał Duży, Kamil Rachwalik.

| Element | Technologia |
|---|---|
| Baza danych | MySQL 8.0 |
| Backend | Python 3.11–3.15, FastAPI |
| Dokumentacja API | Swagger (generowany automatycznie) |
| Frontend (etap 4) | React |

Aplikacja jest przeznaczona wyłącznie dla pracowników firmy i działa w jej sieci wewnętrznej.
Pliki modeli 3D są wydawane tylko zalogowanym użytkownikom.

---

## Struktura repozytorium

```
backend/
├── app/
│   ├── main.py            # start aplikacji, obsługa błędów, lista adresów
│   ├── config.py          # ustawienia z pliku .env
│   ├── database.py        # połączenie z MySQL, zapytania, błędy bazy po polsku
│   ├── security.py        # hasła (bcrypt), tokeny, sprawdzanie ról
│   ├── schemas.py         # walidacja danych wejściowych (Pydantic)
│   ├── walidacja.py       # komunikaty walidacji po polsku
│   ├── pliki.py           # zapis i wydawanie plików STL / 3MF
│   └── routers/           # adresy API pogrupowane tematycznie
│       ├── auth.py        # logowanie
│       ├── czesci.py      # katalog części (operacja 1, transakcja dodania modelu)
│       ├── wersje.py      # wersje plików (operacja 3 - procedura), pobieranie, weryfikacja
│       ├── wydruki.py     # rejestr wydruków
│       ├── raporty.py     # zestawienia (operacja 2 - GROUP BY + HAVING)
│       ├── slowniki.py    # kategorie, materiały, drukarki, marki
│       ├── pojazdy.py     # modele i generacje pojazdów
│       └── uzytkownicy.py # konta i role
├── sql/
│   ├── 01_struktura.sql        # tabele, widok, procedura
│   └── 02_dane_przykladowe.sql # dane testowe
├── narzedzia/
│   ├── uruchom.py              # pierwsze uruchomienie i start serwera (używają go pliki .bat)
│   ├── start.bat               # wspólna część plików .bat
│   └── utworz_baze.py          # tworzy bazę z plików sql/
├── pliki/                      # pliki modeli (przykładowe v1.stl, v2.stl ...)
├── testy/                      # testy automatyczne (pytest)
├── requirements.txt
└── .env.example
dokumentacja/                   # sprawozdania z kolejnych etapów (LaTeX)
uruchom.bat                     # dwuklik: start serwera (pierwszy raz: instalacja, hasło, baza)
nowa_baza.bat                   # dwuklik: baza od nowa z przykładowymi danymi
testy.bat                       # dwuklik: testy automatyczne
```

---

## Uruchomienie (Windows)

Wymagania: **MySQL 8.0** (działająca usługa, np. `MySQL80`) i **Python 3.11–3.15**
(sprawdzone: 3.11, 3.13, 3.14; polecany 3.13). Instalator Pythona:
[python.org/downloads/windows](https://www.python.org/downloads/windows/) –
przy instalacji zaznacz *Add python.exe to PATH*.

### Najprościej: dwuklik

| Plik | Co robi |
|---|---|
| **`uruchom.bat`** | uruchamia serwer i otwiera Swaggera w przeglądarce |
| `nowa_baza.bat` | przywraca bazę do stanu początkowego (pyta o potwierdzenie) |
| `testy.bat` | uruchamia testy automatyczne |

Przy **pierwszym** uruchomieniu `uruchom.bat` sam:
1. tworzy środowisko `.venv` i instaluje biblioteki (około minuty),
2. pyta o użytkownika i hasło do MySQL, sprawdza je i zapisuje w pliku `.env`,
3. tworzy bazę `katalog_modeli_3d` z przykładowymi danymi,
4. uruchamia serwer i otwiera **http://127.0.0.1:8000/docs**.

Przy kolejnych uruchomieniach od razu startuje serwer. Wyłączenie: zamknięcie okna.
Jeśli Windows zapyta, czy uruchomić plik pobrany z internetu – *Uruchom*.

Ten sam program bez plików `.bat` (Windows, macOS, Linux), w katalogu `backend`:
`python -m narzedzia.uruchom` (opcje: `--nowa-baza`, `--testy`).

### Ręcznie, krok po kroku

```powershell
cd backend
py -3.13 -m venv .venv               # środowisko z bibliotekami tylko dla projektu
.venv\Scripts\activate               # włączenie środowiska
pip install -r requirements.txt
copy .env.example .env               # ustawienia: wpisz hasło do MySQL
notepad .env
python -m narzedzia.utworz_baze      # baza od nowa z przykładowymi danymi
uvicorn app.main:app --reload        # start serwera
```

Bazę można też utworzyć w MySQL Workbench: *File → Open SQL Script* → `sql/01_struktura.sql`,
uruchomić, potem to samo dla `sql/02_dane_przykladowe.sql`.

---

## Konta testowe

Wszystkie konta mają hasło **haslo123**.

| Login | Rola | Co może |
|---|---|---|
| `anowak` | Operator druku | wyszukiwanie, pobieranie plików, rejestracja wydruków, weryfikacja wersji |
| `jkowalski` | Projektant | to co wyżej + dodawanie i edycja modeli, nowe wersje, pojazdy, zalecenia druku |
| `mzielinska` | Administrator | wszystko + słowniki, pojazdy, konta, ranking wydruków |

---

## Jak przetestować w Swaggerze

1. Otwórz http://127.0.0.1:8000/docs i kliknij **Authorize** (kłódka). Wpisz login i hasło.
2. Rozwiń operację → **Try it out** → uzupełnij pola → **Execute**.

Przykładowy scenariusz (operacje zaplanowane w etapie 2):

| Krok | Konto | Operacja | Dane |
|---|---|---|---|
| 1 | anowak | `GET /czesci` – wyszukiwanie (operacja 1) | `generacja_id = 1` (VW Golf V) |
| 2 | anowak | `GET /czesci/1/plik` – pobranie pliku | – |
| 3 | anowak | `POST /wydruki` – rejestracja wydruku | przykład z dokumentacji |
| 4 | jkowalski | `POST /czesci/4/wersje` – nowa wersja (operacja 3, procedura) | dowolny plik `.stl` |
| 5 | jkowalski | `POST /czesci` – nowy model (transakcja na 4 tabelach) | nazwa, kategoria, plik |
| 6 | mzielinska | `GET /raporty/wydruki` – ranking (operacja 2) | `od = 2026-09-01`, `do = 2026-10-31` |
| 7 | anowak | `POST /kategorie` – brak uprawnień | odpowiedź **403** |

---

## Adresy API

Wszystkie adresy poza `/auth/login` wymagają zalogowania.
`DELETE` nigdy nie usuwa wiersza z bazy – ustawia `is_active = false` (dezaktywacja).

| Metoda | Adres | Kto | Opis |
|---|---|---|---|
| POST | `/auth/login` | każdy | logowanie, zwraca token |
| GET | `/auth/ja` | zalogowany | dane zalogowanego użytkownika |
| GET | `/czesci` | zalogowany | **operacja 1** – wyszukiwanie z filtrami (pojazd, kategoria, nazwa, materiał, tylko sprawdzone) |
| GET | `/czesci/{id}` | zalogowany | szczegóły: aktualna wersja, pojazdy, zalecenia druku |
| POST | `/czesci` | projektant | nowy model + plik + pojazdy + zalecenia (**transakcja**) |
| PATCH / DELETE | `/czesci/{id}` | projektant | zmiana / dezaktywacja części |
| PUT | `/czesci/{id}/pojazdy` | projektant | lista pasujących pojazdów (**transakcja**) |
| PUT / DELETE | `/czesci/{id}/zalecenia/{material_id}` | projektant | zalecenia druku dla materiału |
| GET | `/czesci/{id}/wersje` | zalogowany | historia wersji |
| POST | `/czesci/{id}/wersje` | projektant | **operacja 3** – nowa wersja pliku (**procedura** `dodaj_wersje_pliku`) |
| GET | `/czesci/{id}/plik`, `/wersje/{id}/plik` | zalogowany | pobranie pliku modelu |
| POST | `/wersje/{id}/weryfikacja` | operator, projektant | oznaczenie wersji jako sprawdzonej |
| POST / GET | `/wydruki` | operator, projektant / zalogowany | rejestracja / historia wydruków |
| GET | `/raporty/wydruki` | administrator | **operacja 2** – ranking i % nieudanych (**GROUP BY + HAVING**) |
| GET | `/raporty/katalog` | zalogowany | liczba modeli wg marki i kategorii |
| GET / POST / PATCH / DELETE | `/kategorie`, `/materialy`, `/drukarki`, `/marki`, `/modele`, `/generacje` | odczyt: zalogowany, zmiany: administrator | słowniki i pojazdy |
| GET / POST / PATCH / DELETE | `/uzytkownicy`, `/role` | administrator | konta i role |
| GET | `/zdrowie` | każdy | czy serwer i baza działają |

Pełny opis z przykładami: Swagger (`/docs`).

---

## Walidacja danych

| Poziom | Gdzie | Przykłady |
|---|---|---|
| 1. Dane wejściowe | `schemas.py` (Pydantic) | wymagane pola, długość tekstów, zakresy temperatur, format e-mail i loginu, data nie z przyszłości, nieznane pola odrzucane |
| 2. Logika aplikacji | routery | czy wskazany rekord istnieje (404) i jest aktywny, wersja sprawdzona tylko po udanym wydruku, administrator nie zablokuje sam siebie, pliki: tylko STL/3MF, zawartość zgodna z formatem, maks. 100 MB |
| 3. Baza danych | `01_struktura.sql` | `NOT NULL`, `UNIQUE`, `CHECK`, klucze obce, jedna aktualna wersja na część |

Błędy wracają zawsze jako JSON z polem `detail` po polsku, np.:

```json
{
  "detail": "Niepoprawne dane wejściowe.",
  "bledy": [{ "pole": "temp_dyszy", "komunikat": "Wartość musi być nie większa niż 350." }]
}
```

| Kod | Znaczenie |
|---|---|
| 401 | brak tokenu / zły token / nieaktywne konto |
| 403 | rola nie ma dostępu do operacji |
| 404 | rekord nie istnieje |
| 409 | konflikt, np. nazwa już istnieje, wersja już zweryfikowana |
| 413 | plik za duży |
| 422 | niepoprawne dane |
| 503 | brak połączenia z bazą |

---

## Testy automatyczne

Testy działają na osobnej bazie `katalog_modeli_3d_testy` (tworzonej automatycznie),
więc nie zmieniają danych do prezentacji. Wymagają działającego MySQL i pliku `.env`.

Dwuklik **`testy.bat`** albo ręcznie (przy włączonym `.venv`):

```powershell
cd backend
pytest
```

---

## Najczęstsze problemy

| Objaw | Rozwiązanie |
|---|---|
| `503 Brak połączenia z bazą danych` | MySQL nie działa albo w `.env` jest złe hasło / port |
| „Brak połączenia z MySQL” przy `uruchom.bat` | menu Start → *Usługi* → `MySQL80` → *Uruchom* (warto ustawić *Typ uruchomienia: Automatyczny*) |
| „running scripts is disabled” przy `activate` (tylko ręczne uruchomienie) | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, potwierdzić; pliki `.bat` tego nie wymagają |
| zmiana hasła do MySQL | usuń plik `backend\.env` i uruchom `uruchom.bat` – zapyta o hasło ponownie |
| `python` nie jest rozpoznawany | zainstaluj Pythona z zaznaczonym *Add python.exe to PATH* |
| `Requires-Python >=3.11` / `No matching distribution found for fastapi` | za stary Python – zainstaluj 3.13 i utwórz środowisko przez `py -3.13 -m venv .venv` (wcześniej usuń folder `.venv`); `uruchom.bat` sam wybiera właściwą wersję |
| `uvicorn` nie jest rozpoznawany | najpierw `.venv\Scripts\activate` |
| port 8000 zajęty | `uvicorn app.main:app --reload --port 8001` |
| Swagger nie wyświetla się (brak internetu) | strona Swaggera pobiera wygląd z internetu; samo API działa bez niego |

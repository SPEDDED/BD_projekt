"""Nowa wersja (operacja 3, procedura), weryfikacja, wydruki, ranking (operacja 2)."""
from testy.pomocnicze import PLIK_STL


# ---------------------------------------------------------------------------
#  Operacja 3: nowa wersja pliku - procedura dodaj_wersje_pliku
# ---------------------------------------------------------------------------

def test_nowa_wersja_staje_sie_aktualna(klient, projektant):
    odp = klient.post("/czesci/4/wersje", files={"plik": ("v2.stl", PLIK_STL)},
                      data={"komentarz": "Poprawione mocowanie"}, headers=projektant)
    assert odp.status_code == 201, odp.text
    assert odp.json()["numer_wersji"] == 2
    historia = klient.get("/czesci/4/wersje", headers=projektant).json()
    assert [(w["numer_wersji"], w["czy_aktualna"]) for w in historia] == [(2, True), (1, False)]
    assert historia[0]["komentarz"] == "Poprawione mocowanie"


def test_bledny_plik_nie_zmienia_aktualnej_wersji(klient, projektant):
    assert klient.post("/czesci/4/wersje", files={"plik": ("v2.obj", PLIK_STL)},
                       headers=projektant).status_code == 422
    assert klient.post("/czesci/4/wersje", files={"plik": ("v2.3mf", PLIK_STL)},
                       headers=projektant).status_code == 422   # w środku nie ma ZIP-a
    historia = klient.get("/czesci/4/wersje", headers=projektant).json()
    assert [(w["numer_wersji"], w["czy_aktualna"]) for w in historia] == [(1, True)]


def test_nowa_wersja_dla_nieistniejacej_czesci(klient, projektant):
    assert klient.post("/czesci/999/wersje", files={"plik": ("a.stl", PLIK_STL)},
                       headers=projektant).status_code == 404


def test_pobranie_wybranej_wersji(klient, operator):
    odp = klient.get("/wersje/1/plik", headers=operator)
    assert odp.status_code == 200
    assert "Klips_tapicerki_drzwi_v1.stl" in odp.headers["content-disposition"]
    assert klient.get("/wersje/999/plik", headers=operator).status_code == 404


# ---------------------------------------------------------------------------
#  Weryfikacja wersji
# ---------------------------------------------------------------------------

def test_weryfikacja_wersji(klient, operator):
    # wersja 10 (Pokrętło nawiewu) ma udane wydruki i nie jest zweryfikowana
    odp = klient.post("/wersje/10/weryfikacja", json={"uwagi": "Pasuje"}, headers=operator)
    assert odp.status_code == 201
    assert odp.json()["zweryfikowal"] == "Anna Nowak"
    assert klient.post("/wersje/10/weryfikacja", headers=operator).status_code == 409   # drugi raz


def test_weryfikacja_bez_udanego_wydruku(klient, operator):
    # wersja 11 ma tylko nieudany wydruk, wersja 15 nie ma żadnego
    assert klient.post("/wersje/11/weryfikacja", headers=operator).status_code == 400
    assert klient.post("/wersje/15/weryfikacja", headers=operator).status_code == 400


# ---------------------------------------------------------------------------
#  Wydruki
# ---------------------------------------------------------------------------

WYDRUK = {"wersja_pliku_id": 2, "material_id": 2, "drukarka_id": 1, "wynik": "udany"}


def test_rejestracja_wydruku(klient, operator):
    odp = klient.post("/wydruki", json=WYDRUK, headers=operator)
    assert odp.status_code == 201
    assert odp.json()["operator"] == "Anna Nowak"
    assert odp.json()["czesc"] == "Klips tapicerki drzwi"


def test_walidacja_wydruku(klient, operator, admin):
    assert klient.post("/wydruki", json={**WYDRUK, "wynik": "średnio"}, headers=operator).status_code == 422
    assert klient.post("/wydruki", json={**WYDRUK, "data_wydruku": "2099-01-01T10:00"},
                       headers=operator).status_code == 422
    assert klient.post("/wydruki", json={**WYDRUK, "drukarka_id": 99}, headers=operator).status_code == 404
    klient.delete("/drukarki/3", headers=admin)    # wycofana drukarka
    odp = klient.post("/wydruki", json={**WYDRUK, "drukarka_id": 3}, headers=operator)
    assert odp.status_code == 400 and "nieaktywnego" in odp.json()["detail"]


def test_historia_wydrukow_czesci(klient, operator):
    odp = klient.get("/wydruki", params={"czesc_id": 1, "wynik": "nieudany"}, headers=operator)
    assert [w["uwagi"] for w in odp.json()] == ["Pękający zatrzask"]
    assert klient.get("/wydruki", params={"od": "2026-10-10", "do": "2026-10-01"},
                      headers=operator).status_code == 422


# ---------------------------------------------------------------------------
#  Operacja 2: ranking (GROUP BY + HAVING) i zestawienie katalogu
# ---------------------------------------------------------------------------

def test_ranking_wydrukow(klient, admin):
    odp = klient.get("/raporty/wydruki", params={"od": "2026-09-01", "do": "2026-10-31"}, headers=admin)
    assert odp.status_code == 200
    ranking = odp.json()
    assert len(ranking) == 5                       # HAVING odrzucił części z < 3 wydrukami
    assert ranking[0] == {"czesc_id": 1, "czesc": "Klips tapicerki drzwi",
                          "wydruki": 8, "nieudane": 1, "procent_nieudanych": 12.5}
    assert klient.get("/raporty/wydruki", params={"od": "2026-10-31", "do": "2026-09-01"},
                      headers=admin).status_code == 422


def test_zestawienie_katalogu(klient, operator):
    dane = klient.get("/raporty/katalog", headers=operator).json()
    wg_marki = {w["marka"]: w["liczba_modeli"] for w in dane["wg_marki"]}
    assert wg_marki == {"Volkswagen": 7, "Skoda": 3, "BMW": 1, "Toyota": 1}


# ---------------------------------------------------------------------------
#  Sprawdzanie plików: binarny STL, 3MF, limit rozmiaru
# ---------------------------------------------------------------------------

def test_akceptowane_formaty_plikow(klient, projektant):
    import io
    import struct
    import zipfile

    binarny_stl = b"\0" * 80 + struct.pack("<I", 1) + b"\0" * 50
    assert klient.post("/czesci/4/wersje", files={"plik": ("b.stl", binarny_stl)},
                       headers=projektant).status_code == 201

    bufor = io.BytesIO()
    with zipfile.ZipFile(bufor, "w") as z:
        z.writestr("3D/3dmodel.model", "<model/>")
    odp = klient.post("/czesci/4/wersje", files={"plik": ("m.3mf", bufor.getvalue())}, headers=projektant)
    assert odp.status_code == 201
    assert odp.json()["format_pliku"] == "3MF"
    assert odp.json()["numer_wersji"] == 3


def test_za_duzy_plik(klient, projektant, monkeypatch):
    from app import config
    monkeypatch.setattr(config, "MAKS_ROZMIAR_MODELU_MB", 0)    # na czas testu limit 0 MB
    odp = klient.post("/czesci/4/wersje", files={"plik": ("v.stl", PLIK_STL)}, headers=projektant)
    assert odp.status_code == 413

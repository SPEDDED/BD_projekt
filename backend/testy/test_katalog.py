"""Wyszukiwanie (operacja 1), szczegóły, dodawanie części (transakcja), pojazdy, zalecenia."""
import json

from app import config
from testy.pomocnicze import PLIK_STL


# ---------------------------------------------------------------------------
#  Operacja 1: wyszukiwanie
# ---------------------------------------------------------------------------

def test_wyszukiwanie_dla_golfa_v(klient, operator):
    odp = klient.get("/czesci", params={"generacja_id": 1}, headers=operator)
    assert odp.status_code == 200
    dane = odp.json()
    assert dane["liczba_wynikow"] == 5
    klips = next(w for w in dane["wyniki"] if w["czesc"] == "Klips tapicerki drzwi")
    assert klips["aktualna_wersja"] == 2
    assert klips["sprawdzona"] is True
    assert klips["zalecane_materialy"] == "ASA, PETG"


def test_filtry_wyszukiwania(klient, operator):
    sprawdzone = klient.get("/czesci", params={"generacja_id": 1, "tylko_sprawdzone": True}, headers=operator)
    assert all(w["sprawdzona"] for w in sprawdzone.json()["wyniki"])
    assert sprawdzone.json()["liczba_wynikow"] == 3

    asa = klient.get("/czesci", params={"generacja_id": 1, "material_id": 3}, headers=operator).json()
    assert {w["czesc"] for w in asa["wyniki"]} == {"Klips tapicerki drzwi", "Zaślepka haka holowniczego"}

    fraza = klient.get("/czesci", params={"fraza": "klips"}, headers=operator).json()
    assert {w["czesc"] for w in fraza["wyniki"]} == {"Klips tapicerki drzwi", "Klips listwy progowej"}


def test_brak_wynikow_to_pusta_lista(klient, operator):
    odp = klient.get("/czesci", params={"generacja_id": 1, "kategoria_id": 5}, headers=operator)
    assert odp.status_code == 200
    assert odp.json() == {"liczba_wynikow": 0, "wyniki": []}


def test_nieistniejacy_pojazd_daje_404(klient, operator):
    odp = klient.get("/czesci", params={"generacja_id": 999}, headers=operator)
    assert odp.status_code == 404


def test_zly_parametr_daje_422_po_polsku(klient, operator):
    odp = klient.get("/czesci", params={"limit": 0}, headers=operator)
    assert odp.status_code == 422
    assert odp.json()["bledy"][0] == {"pole": "limit", "komunikat": "Wartość musi być nie mniejsza niż 1."}


def test_szczegoly_czesci(klient, operator):
    dane = klient.get("/czesci/1", headers=operator).json()
    assert dane["aktualna_wersja"]["numer_wersji"] == 2
    assert len(dane["pojazdy"]) == 4
    assert {z["material"] for z in dane["zalecenia_druku"]} == {"PETG", "ASA"}
    assert klient.get("/czesci/999", headers=operator).status_code == 404


# ---------------------------------------------------------------------------
#  Dodanie modelu - transakcja na 4 tabelach
# ---------------------------------------------------------------------------

ZALECENIA = [{"material_id": 2, "temp_dyszy": 240, "temp_stolu": 80,
              "wysokosc_warstwy": 0.2, "wypelnienie": 40, "nawiew": 50}]


def _dodaj(klient, naglowki, plik=("zaslepka.stl", PLIK_STL), **pola):
    dane = {"nazwa": "Zaślepka śruby lusterka", "kategoria_id": "3", "generacje": "1,2",
            "zalecenia_druku": json.dumps(ZALECENIA), **pola}
    return klient.post("/czesci", data=dane, files={"plik": plik}, headers=naglowki)


def _liczba_czesci(klient, admin):
    return klient.get("/czesci", params={"limit": 200}, headers=admin).json()["liczba_wynikow"]


def test_dodanie_modelu_zapisuje_wszystkie_tabele(klient, projektant):
    odp = _dodaj(klient, projektant)
    assert odp.status_code == 201, odp.text
    czesc = odp.json()
    assert czesc["autor"] == "Jan Kowalski"
    assert czesc["aktualna_wersja"]["numer_wersji"] == 1
    assert len(czesc["pojazdy"]) == 2
    assert czesc["zalecenia_druku"][0]["material"] == "PETG"
    # plik da się pobrać
    plik = klient.get(f"/czesci/{czesc['id']}/plik", headers=projektant)
    assert plik.status_code == 200 and plik.content == PLIK_STL


def test_blad_w_trakcie_transakcji_cofa_wszystko(klient, projektant, admin):
    przed = _liczba_czesci(klient, admin)
    pliki_przed = set(config.KATALOG_PLIKOW.rglob("*.*"))
    # plik ma rozszerzenie .stl, ale w środku jest coś innego -> błąd PO dodaniu części
    odp = _dodaj(klient, projektant, plik=("zly.stl", b"to nie jest model 3d, tylko tekst"))
    assert odp.status_code == 422
    assert _liczba_czesci(klient, admin) == przed                     # część wycofana (ROLLBACK)
    assert set(config.KATALOG_PLIKOW.rglob("*.*")) == pliki_przed     # plik usunięty z dysku


def test_dodanie_modelu_walidacje(klient, projektant):
    assert _dodaj(klient, projektant, plik=("model.obj", PLIK_STL)).status_code == 422
    assert _dodaj(klient, projektant, plik=("pusty.stl", b"")).status_code == 422
    assert _dodaj(klient, projektant, nazwa="   ").status_code == 422
    assert _dodaj(klient, projektant, kategoria_id="999").status_code == 404
    assert _dodaj(klient, projektant, generacje="1,abc").status_code == 422
    zla_temperatura = [{**ZALECENIA[0], "temp_dyszy": 500}]
    odp = _dodaj(klient, projektant, zalecenia_druku=json.dumps(zla_temperatura))
    assert odp.status_code == 422
    assert odp.json()["bledy"][0]["pole"] == "zalecenia_druku.0.temp_dyszy"
    assert _dodaj(klient, projektant, zalecenia_druku="[{zly json").status_code == 422


def test_operator_nie_moze_dodac_modelu(klient, operator):
    assert _dodaj(klient, operator).status_code == 403


# ---------------------------------------------------------------------------
#  Zmiana, dezaktywacja, pojazdy, zalecenia
# ---------------------------------------------------------------------------

def test_zmiana_i_dezaktywacja_czesci(klient, projektant, operator):
    odp = klient.patch("/czesci/4", json={"nazwa": "Osłona hamulca ręcznego"}, headers=projektant)
    assert odp.json()["nazwa"] == "Osłona hamulca ręcznego"
    assert klient.patch("/czesci/4", json={"nazwa": None}, headers=projektant).status_code == 422
    assert klient.patch("/czesci/4", json={}, headers=projektant).status_code == 400
    assert klient.patch("/czesci/4", json={"cena": 5}, headers=projektant).status_code == 422

    assert klient.delete("/czesci/4", headers=projektant).status_code == 200
    wyniki = klient.get("/czesci", params={"generacja_id": 1}, headers=operator).json()["wyniki"]
    assert 4 not in {w["czesc_id"] for w in wyniki}                 # zniknęła z katalogu
    assert klient.get("/czesci/4", headers=operator).status_code == 200   # ale jest w bazie


def test_ustawienie_pojazdow(klient, projektant):
    odp = klient.put("/czesci/1/pojazdy", json={"generacje": [1, 5, 5]}, headers=projektant)
    assert odp.status_code == 200
    assert {p["generacja_id"] for p in odp.json()} == {1, 5}
    assert klient.put("/czesci/1/pojazdy", json={"generacje": [1, 999]}, headers=projektant).status_code == 404
    # błąd nie zmienił listy
    assert len(klient.get("/czesci/1", headers=projektant).json()["pojazdy"]) == 2


def test_zalecenia_druku_dodanie_zmiana_walidacja(klient, projektant):
    ustawienia = {"temp_dyszy": 210, "temp_stolu": 60, "wysokosc_warstwy": 0.15, "wypelnienie": 20, "nawiew": 100}
    odp = klient.put("/czesci/1/zalecenia/1", json=ustawienia, headers=projektant)
    assert odp.status_code == 200
    assert {z["material"] for z in odp.json()} == {"ASA", "PETG", "PLA"}
    # drugi raz ten sam materiał = nadpisanie, nie duplikat
    odp = klient.put("/czesci/1/zalecenia/1", json={**ustawienia, "temp_dyszy": 215}, headers=projektant)
    assert next(z for z in odp.json() if z["material"] == "PLA")["temp_dyszy"] == 215
    assert klient.put("/czesci/1/zalecenia/1", json={**ustawienia, "temp_stolu": 200},
                      headers=projektant).status_code == 422
    assert klient.put("/czesci/1/zalecenia/1", json={**ustawienia, "wysokosc_warstwy": 0.123},
                      headers=projektant).status_code == 422
    assert klient.delete("/czesci/1/zalecenia/1", headers=projektant).status_code == 200
    assert klient.delete("/czesci/1/zalecenia/1", headers=projektant).status_code == 404

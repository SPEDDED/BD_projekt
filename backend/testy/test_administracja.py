"""Słowniki, pojazdy i konta (administrator)."""


def test_slownik_dodanie_duplikat_zmiana_dezaktywacja(klient, admin, operator):
    odp = klient.post("/materialy", json={"nazwa": "  PA12  ", "opis": "Nylon"}, headers=admin)
    assert odp.status_code == 201
    nowy = odp.json()
    assert nowy["nazwa"] == "PA12"                       # spacje usunięte
    # duplikat nazwy - pilnuje ograniczenie UNIQUE w bazie
    odp = klient.post("/materialy", json={"nazwa": "PA12"}, headers=admin)
    assert odp.status_code == 409
    assert odp.json()["detail"] == "Materiał o tej nazwie już istnieje."
    assert klient.post("/materialy", json={"nazwa": "   "}, headers=admin).status_code == 422

    assert klient.patch(f"/materialy/{nowy['id']}", json={"opis": "Poliamid"}, headers=admin).json()["opis"] == "Poliamid"
    assert klient.delete(f"/materialy/{nowy['id']}", headers=admin).status_code == 200
    aktywne = {m["nazwa"] for m in klient.get("/materialy", headers=operator).json()}
    wszystkie = {m["nazwa"] for m in klient.get("/materialy?tylko_aktywne=false", headers=operator).json()}
    assert "PA12" not in aktywne and "PA12" in wszystkie
    # przywrócenie
    assert klient.patch(f"/materialy/{nowy['id']}", json={"is_active": True}, headers=admin).json()["is_active"] is True


def test_generacja_lata_walidacja_dwupoziomowa(klient, admin):
    # 1. poziom: schemat (Pydantic) - oba lata w jednym zapytaniu
    odp = klient.post("/generacje", json={"model_pojazdu_id": 1, "oznaczenie": "VII", "rok_od": 2012, "rok_do": 2008},
                      headers=admin)
    assert odp.status_code == 422
    # 2. poziom: baza (CHECK) - zmiana tylko jednego roku przy istniejącym drugim
    odp = klient.patch("/generacje/1", json={"rok_do": 1999}, headers=admin)   # Golf V: rok_od 2003
    assert odp.status_code == 422
    assert odp.json()["detail"] == "Rok końca produkcji nie może być wcześniejszy niż rok początku."


def test_modele_i_generacje(klient, admin, operator):
    model = klient.post("/modele", json={"marka_id": 1, "nazwa": "Jetta"}, headers=admin)
    assert model.status_code == 201
    assert klient.post("/modele", json={"marka_id": 1, "nazwa": "Jetta"}, headers=admin).status_code == 409
    assert klient.post("/modele", json={"marka_id": 99, "nazwa": "X"}, headers=admin).status_code == 404
    generacja = klient.post("/generacje", json={"model_pojazdu_id": model.json()["id"], "oznaczenie": "V",
                                                "rok_od": 2005, "rok_do": 2010}, headers=admin)
    assert generacja.status_code == 201
    lista = klient.get("/generacje", params={"marka_id": 1}, headers=operator).json()
    assert ("Jetta", "V") in {(g["model"], g["oznaczenie"]) for g in lista}


def test_konta(klient, admin):
    nowe = {"login": "kzielony", "haslo": "bezpieczne123", "imie": "Karol", "nazwisko": "Zielony",
            "email": "karol@firma.pl", "rola_id": 1}
    odp = klient.post("/uzytkownicy", json=nowe, headers=admin)
    assert odp.status_code == 201
    assert "haslo" not in odp.json()
    # nowe konto może się zalogować
    assert klient.post("/auth/login", data={"username": "kzielony", "password": "bezpieczne123"}).status_code == 200
    # walidacje
    assert klient.post("/uzytkownicy", json=nowe, headers=admin).status_code == 409                 # login zajęty
    assert klient.post("/uzytkownicy", json={**nowe, "login": "ab"}, headers=admin).status_code == 422
    assert klient.post("/uzytkownicy", json={**nowe, "login": "Duze Litery"}, headers=admin).status_code == 422
    assert klient.post("/uzytkownicy", json={**nowe, "login": "inny", "haslo": "krotkie"}, headers=admin).status_code == 422
    assert klient.post("/uzytkownicy", json={**nowe, "login": "inny", "email": "zly-email"}, headers=admin).status_code == 422
    assert klient.post("/uzytkownicy", json={**nowe, "login": "inny", "email": None, "rola_id": 9}, headers=admin).status_code == 404


def test_administrator_nie_moze_zablokowac_sam_siebie(klient, admin):
    assert klient.delete("/uzytkownicy/4", headers=admin).status_code == 400
    assert klient.patch("/uzytkownicy/4", json={"rola_id": 1}, headers=admin).status_code == 400
    assert klient.patch("/uzytkownicy/4", json={"imie": "Maria Anna"}, headers=admin).status_code == 200


def test_zmiana_hasla(klient, admin):
    assert klient.patch("/uzytkownicy/2", json={"haslo": "nowehaslo456"}, headers=admin).status_code == 200
    assert klient.post("/auth/login", data={"username": "anowak", "password": "haslo123"}).status_code == 401
    assert klient.post("/auth/login", data={"username": "anowak", "password": "nowehaslo456"}).status_code == 200

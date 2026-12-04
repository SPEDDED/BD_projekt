"""Logowanie, tokeny i uprawnienia ról."""
from testy.pomocnicze import zaloguj


def test_poprawne_logowanie_zwraca_token(klient):
    odp = klient.post("/auth/login", data={"username": "anowak", "password": "haslo123"})
    assert odp.status_code == 200
    dane = odp.json()
    assert dane["token_type"] == "bearer"
    assert dane["uzytkownik"]["rola"] == "Operator druku"
    assert "haslo" not in dane["uzytkownik"]


def test_zle_haslo_i_nieznany_login_daja_ten_sam_komunikat(klient):
    zle_haslo = klient.post("/auth/login", data={"username": "anowak", "password": "zle"})
    brak_konta = klient.post("/auth/login", data={"username": "nieistnieje", "password": "zle"})
    assert zle_haslo.status_code == brak_konta.status_code == 401
    assert zle_haslo.json() == brak_konta.json()


def test_bez_tokenu_brak_dostepu(klient):
    odp = klient.get("/czesci")
    assert odp.status_code == 401
    assert "Zaloguj" in odp.json()["detail"]


def test_podrobiony_token_jest_odrzucany(klient):
    odp = klient.get("/czesci", headers={"Authorization": "Bearer abc.def.ghi"})
    assert odp.status_code == 401


def test_ja_zwraca_zalogowanego(klient, projektant):
    odp = klient.get("/auth/ja", headers=projektant)
    assert odp.json()["login"] == "jkowalski"


def test_operator_nie_moze_dodawac_kategorii(klient, operator):
    odp = klient.post("/kategorie", json={"nazwa": "Nowa"}, headers=operator)
    assert odp.status_code == 403


def test_operator_nie_widzi_rankingu(klient, operator):
    odp = klient.get("/raporty/wydruki?od=2026-09-01&do=2026-10-31", headers=operator)
    assert odp.status_code == 403


def test_dezaktywowane_konto_nie_moze_sie_zalogowac(klient, admin):
    assert klient.delete("/uzytkownicy/3", headers=admin).status_code == 200
    odp = klient.post("/auth/login", data={"username": "pwisniewski", "password": "haslo123"})
    assert odp.status_code == 403


def test_token_dezaktywowanego_konta_przestaje_dzialac(klient, admin):
    token_operatora = zaloguj(klient, "pwisniewski")
    assert klient.get("/czesci", headers=token_operatora).status_code == 200
    klient.delete("/uzytkownicy/3", headers=admin)
    assert klient.get("/czesci", headers=token_operatora).status_code == 401

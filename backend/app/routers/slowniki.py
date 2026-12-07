"""Słowniki: kategorie, materiały, drukarki, marki."""
from fastapi import APIRouter, Depends, Query

from app.database import baza, pobierz_lub_404, wiele, wstaw, wykonaj, zaktualizuj
from app.schemas import (
    DrukarkaNowa, DrukarkaZmiana, KategoriaNowa, KategoriaZmiana, Komunikat,
    MarkaNowa, MarkaZmiana, MaterialNowy, MaterialZmiana,
)
from app.security import ADMINISTRATOR, aktualny_uzytkownik, wymagaj_roli


def utworz_router_slownika(tabela: str, adres: str, opis: str, tag: str,
                           SchematNowy, SchematZmiana) -> APIRouter:
    """Router CRUD dla tabeli słownikowej; `opis` trafia do komunikatów błędów."""
    router = APIRouter(prefix=f"/{adres}", tags=[tag])
    kolumny = ", ".join(SchematNowy.model_fields)

    @router.get("", summary=f"Lista: {adres}")
    def lista(
        tylko_aktywne: bool = Query(True, description="false - także nieaktywne"),
        db=Depends(baza),
        _uzytkownik=Depends(aktualny_uzytkownik),
    ):
        warunek = "WHERE is_active" if tylko_aktywne else ""
        return wiele(db, f"SELECT id, {kolumny}, is_active, created_at, updated_at "
                         f"FROM {tabela} {warunek} ORDER BY nazwa")

    @router.get("/{rekord_id}", summary=f"Jeden rekord: {opis}")
    def pobierz(rekord_id: int, db=Depends(baza), _uzytkownik=Depends(aktualny_uzytkownik)):
        return pobierz_lub_404(db, tabela, rekord_id, opis)

    @router.post("", status_code=201, summary=f"Dodanie: {opis}")
    def dodaj(dane: SchematNowy, db=Depends(baza), _uzytkownik=Depends(wymagaj_roli(ADMINISTRATOR))):
        wartosci = dane.model_dump()
        znaczniki = ", ".join(["%s"] * len(wartosci))
        nowe_id = wstaw(db, f"INSERT INTO {tabela} ({kolumny}) VALUES ({znaczniki})",
                        list(wartosci.values()))
        db.commit()
        return pobierz_lub_404(db, tabela, nowe_id, opis)

    @router.patch("/{rekord_id}", summary=f"Zmiana: {opis}")
    def zmien(rekord_id: int, dane: SchematZmiana, db=Depends(baza), _uzytkownik=Depends(wymagaj_roli(ADMINISTRATOR))):
        pobierz_lub_404(db, tabela, rekord_id, opis)
        zaktualizuj(db, tabela, rekord_id, dane.model_dump(exclude_unset=True))
        db.commit()
        return pobierz_lub_404(db, tabela, rekord_id, opis)

    @router.delete("/{rekord_id}", response_model=Komunikat, summary=f"Dezaktywacja: {opis}")
    def dezaktywuj(rekord_id: int, db=Depends(baza), _uzytkownik=Depends(wymagaj_roli(ADMINISTRATOR))):
        pobierz_lub_404(db, tabela, rekord_id, opis)
        wykonaj(db, f"UPDATE {tabela} SET is_active = FALSE WHERE id = %s", (rekord_id,))
        db.commit()
        return {"komunikat": f"Dezaktywowano: {opis} o id {rekord_id}. Dane historyczne zostają w bazie."}

    return router


kategorie = utworz_router_slownika("kategoria", "kategorie", "kategoria", "Słowniki",
                                   KategoriaNowa, KategoriaZmiana)
materialy = utworz_router_slownika("material", "materialy", "materiał", "Słowniki",
                                   MaterialNowy, MaterialZmiana)
drukarki = utworz_router_slownika("drukarka", "drukarki", "drukarka", "Słowniki",
                                  DrukarkaNowa, DrukarkaZmiana)
marki = utworz_router_slownika("marka", "marki", "marka", "Pojazdy",
                               MarkaNowa, MarkaZmiana)

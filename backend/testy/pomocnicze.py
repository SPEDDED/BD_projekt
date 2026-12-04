"""Stałe i funkcje pomocnicze używane w testach."""

# Prawidłowy, malutki plik STL (jeden trójkąt)
PLIK_STL = b"solid test\n facet normal 0 0 1\n  outer loop\n   vertex 0 0 0\n   vertex 1 0 0\n   vertex 0 1 0\n  endloop\n endfacet\nendsolid test\n"


def zaloguj(klient, login: str, haslo: str = "haslo123") -> dict:
    """Loguje się i zwraca nagłówek z tokenem do kolejnych zapytań."""
    odp = klient.post("/auth/login", data={"username": login, "password": haslo})
    assert odp.status_code == 200, odp.text
    return {"Authorization": f"Bearer {odp.json()['access_token']}"}

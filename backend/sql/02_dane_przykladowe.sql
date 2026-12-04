-- ============================================================================
--  Katalog modeli 3D części samochodowych - przykładowe dane
--  Uruchamiać PO skrypcie 01_struktura.sql (który tworzy pustą bazę).
--  Dane są zmyślone i służą do sprawdzania zapytań.
--
--  Konta testowe - wszystkie mają hasło:  haslo123
--    jkowalski    Projektant
--    anowak       Operator druku
--    pwisniewski  Operator druku
--    mzielinska   Administrator
-- ============================================================================

USE katalog_modeli_3d;

-- ----------------------------------------------------------------------------
--  Użytkownicy
-- ----------------------------------------------------------------------------
INSERT INTO rola (id, nazwa) VALUES
  (1, 'Operator druku'),
  (2, 'Projektant'),
  (3, 'Administrator');

-- Hasła: zapisany jest skrót bcrypt hasła "haslo123", a nie samo hasło.
INSERT INTO uzytkownik (id, login, haslo, imie, nazwisko, email, rola_id) VALUES
  (1, 'jkowalski',   '$2b$12$VEpCdS0dSm2h9EGYxLUn4OqBOn8/9KDQoq4ObRKmvojh3GhyGxaYO', 'Jan',   'Kowalski',   'jan.kowalski@firma.pl',   2),
  (2, 'anowak',      '$2b$12$o5RFKBh2e585ftkWPlLDDu1EoaCL1wxxxOBIcyJKrjuElTJbQXXCi', 'Anna',  'Nowak',      'anna.nowak@firma.pl',     1),
  (3, 'pwisniewski', '$2b$12$bLRXKiaqaNL9rKXh.Dpkuu3z.lEIDeiI8jucCYqPqg4HK3juJ0EWK', 'Piotr', 'Wiśniewski', NULL,                      1),
  (4, 'mzielinska',  '$2b$12$yZtn5I6eKmy/QDKqrV7BGew9558jxWiMPugpFvmmpcNGT4djJ4MJC', 'Maria', 'Zielińska',  'maria.zielinska@firma.pl', 3);

-- ----------------------------------------------------------------------------
--  Dane słownikowe
-- ----------------------------------------------------------------------------
INSERT INTO kategoria (id, nazwa, opis) VALUES
  (1, 'Wnętrze',   'Elementy wyposażenia kabiny'),
  (2, 'Mocowania', 'Klipsy, zaczepy i spinki'),
  (3, 'Zaślepki',  'Zaślepki otworów w nadwoziu i wnętrzu'),
  (4, 'Uchwyty',   'Uchwyty na kubki, telefony i drobiazgi'),
  (5, 'Nadwozie',  'Elementy zewnętrzne pojazdu');

INSERT INTO material (id, nazwa, opis) VALUES
  (1, 'PLA',  'Łatwy w druku, mało odporny na temperaturę'),
  (2, 'PETG', 'Wytrzymały, odporny na wilgoć'),
  (3, 'ASA',  'Odporny na promieniowanie UV i wysoką temperaturę'),
  (4, 'TPU',  'Elastyczny');

INSERT INTO drukarka (id, nazwa, model_urzadzenia) VALUES
  (1, 'Drukarka 1', 'Prusa MK4'),
  (2, 'Drukarka 2', 'Bambu Lab P1S'),
  (3, 'Drukarka 3', 'Qidi X-Plus 3');

-- ----------------------------------------------------------------------------
--  Pojazdy
-- ----------------------------------------------------------------------------
INSERT INTO marka (id, nazwa) VALUES
  (1, 'Volkswagen'),
  (2, 'Skoda'),
  (3, 'Toyota'),
  (4, 'BMW');

INSERT INTO model_pojazdu (id, marka_id, nazwa) VALUES
  (1, 1, 'Golf'),
  (2, 1, 'Passat'),
  (3, 2, 'Octavia'),
  (4, 3, 'Corolla'),
  (5, 4, 'Seria 3');

INSERT INTO generacja (id, model_pojazdu_id, oznaczenie, rok_od, rok_do) VALUES
  (1, 1, 'V',    2003, 2008),
  (2, 1, 'VI',   2008, 2012),
  (3, 2, 'B6',   2005, 2010),
  (4, 3, 'II',   2004, 2013),
  (5, 4, 'E12',  2001, 2007),
  (6, 5, 'E90',  2005, 2012),
  (7, 1, 'VIII', 2019, NULL);

-- ----------------------------------------------------------------------------
--  Katalog części
-- ----------------------------------------------------------------------------
INSERT INTO czesc (id, nazwa, opis, kategoria_id, autor_id) VALUES
  (1,  'Klips tapicerki drzwi',             'Klips mocujący boczek drzwi',          2, 1),
  (2,  'Zaślepka haka holowniczego',        'Zaślepka w zderzaku tylnym',           3, 1),
  (3,  'Uchwyt na kubek',                   'Wkład do konsoli środkowej',           4, 1),
  (4,  'Osłona dźwigni hamulca',            'Osłona hamulca ręcznego',              1, 1),
  (5,  'Zaczep rolety bagażnika',           'Zaczep mocujący roletę',               2, 1),
  (6,  'Pokrętło nawiewu',                  'Pokrętło regulacji nawiewu',           1, 1),
  (7,  'Zaślepka spryskiwacza reflektora',  'Zaślepka w zderzaku przednim',         3, 1),
  (8,  'Uchwyt telefonu do kratki nawiewu', 'Uchwyt montowany w kratce',            4, 1),
  (9,  'Klips listwy progowej',             'Klips mocujący listwę progu',          5, 1),
  (10, 'Zaślepka czujnika parkowania',      'Zaślepka otworu po czujniku',          3, 1);

-- Wersje plików; w każdej części dokładnie jedna wersja ma czy_aktualna = TRUE
INSERT INTO wersja_pliku (id, czesc_id, numer_wersji, sciezka_pliku, format_pliku, komentarz, autor_id, czy_aktualna) VALUES
  (1,  1,  1, 'czesc_1/v1.stl',  'STL', 'Pierwsza wersja',            1, FALSE),
  (2,  1,  2, 'czesc_1/v2.stl',  'STL', 'Pogrubiony zatrzask',        1, TRUE),
  (3,  2,  1, 'czesc_2/v1.stl',  'STL', 'Pierwsza wersja',            1, TRUE),
  (4,  3,  1, 'czesc_3/v1.stl',  'STL', 'Pierwsza wersja',            1, FALSE),
  (5,  3,  2, 'czesc_3/v2.stl',  'STL', 'Poprawione wymiary',         1, FALSE),
  (6,  3,  3, 'czesc_3/v3.stl',  'STL', 'Dodane żebra wzmacniające',  1, TRUE),
  (7,  4,  1, 'czesc_4/v1.stl',  'STL', 'Pierwsza wersja',            1, TRUE),
  (8,  5,  1, 'czesc_5/v1.stl',  'STL', 'Pierwsza wersja',            1, FALSE),
  (9,  5,  2, 'czesc_5/v2.3mf',  '3MF', 'Zmieniony kąt zaczepu',      1, TRUE),
  (10, 6,  1, 'czesc_6/v1.stl',  'STL', 'Pierwsza wersja',            1, TRUE),
  (11, 7,  1, 'czesc_7/v1.3mf',  '3MF', 'Pierwsza wersja',            1, TRUE),
  (12, 8,  1, 'czesc_8/v1.stl',  'STL', 'Pierwsza wersja',            1, FALSE),
  (13, 8,  2, 'czesc_8/v2.stl',  'STL', 'Mocniejszy zaczep',          1, TRUE),
  (14, 9,  1, 'czesc_9/v1.stl',  'STL', 'Pierwsza wersja',            1, TRUE),
  (15, 10, 1, 'czesc_10/v1.stl', 'STL', 'Pierwsza wersja',            1, TRUE);

-- Do jakich generacji pasują części (powiązanie wiele do wielu)
INSERT INTO czesc_generacja (czesc_id, generacja_id) VALUES
  (1, 1), (1, 2), (1, 3), (1, 4),   -- klips: Golf V, Golf VI, Passat B6, Octavia II
  (2, 1), (2, 2),                   -- zaślepka haka: Golf V, Golf VI
  (3, 1),
  (4, 1), (4, 4),
  (5, 3),
  (6, 1), (6, 2),
  (7, 4),
  (8, 5),
  (9, 6),
  (10, 7);

-- Zalecane ustawienia druku (część + materiał)
INSERT INTO profil_druku (czesc_id, material_id, temp_dyszy, temp_stolu, wysokosc_warstwy, wypelnienie, nawiew, uwagi) VALUES
  (1,  2, 240,  80, 0.20,  40,  50, 'Drukować zatrzaskiem do góry'),
  (1,  3, 255, 100, 0.20,  40,  20, 'Do aut parkowanych na słońcu'),
  (2,  3, 255, 100, 0.20,  60,  20, NULL),
  (3,  2, 240,  80, 0.20,  20,  50, NULL),
  (4,  1, 210,  60, 0.20,  15, 100, NULL),
  (5,  2, 240,  80, 0.16,  50,  50, NULL),
  (6,  1, 210,  60, 0.12,  20, 100, 'Mała warstwa dla gładkiej powierzchni'),
  (6,  2, 240,  80, 0.16,  20,  50, NULL),
  (7,  3, 255, 100, 0.12, 100,  20, NULL),
  (8,  2, 240,  80, 0.20,  30,  50, NULL),
  (9,  2, 240,  80, 0.20, 100,  50, NULL),
  (9,  3, 255, 100, 0.20, 100,  20, NULL),
  (10, 3, 255, 100, 0.16,  60,  20, NULL);

-- ----------------------------------------------------------------------------
--  Wydruki
-- ----------------------------------------------------------------------------
INSERT INTO wydruk (id, wersja_pliku_id, material_id, drukarka_id, operator_id, data_wydruku, wynik, uwagi) VALUES
  (1,  1,  2, 1, 2, '2026-09-02 10:00', 'nieudany', 'Pękający zatrzask'),
  (2,  2,  2, 1, 2, '2026-09-03 09:30', 'udany',    NULL),
  (3,  2,  2, 2, 3, '2026-09-10 12:00', 'udany',    NULL),
  (4,  2,  3, 2, 3, '2026-09-18 14:00', 'udany',    NULL),
  (5,  2,  2, 1, 2, '2026-09-25 08:45', 'udany',    NULL),
  (6,  2,  2, 3, 2, '2026-10-02 11:15', 'udany',    NULL),
  (7,  2,  3, 2, 3, '2026-10-09 13:00', 'udany',    NULL),
  (8,  2,  2, 1, 2, '2026-10-16 10:30', 'udany',    NULL),
  (9,  3,  3, 2, 3, '2026-09-05 10:00', 'nieudany', 'Odklejenie od stołu'),
  (10, 3,  3, 2, 3, '2026-09-05 15:00', 'udany',    NULL),
  (11, 3,  3, 3, 2, '2026-09-20 09:00', 'udany',    NULL),
  (12, 3,  3, 2, 3, '2026-10-01 10:00', 'nieudany', 'Rozwarstwienie'),
  (13, 3,  3, 2, 3, '2026-10-12 11:00', 'udany',    NULL),
  (14, 3,  3, 3, 2, '2026-10-20 12:00', 'udany',    NULL),
  (15, 4,  2, 1, 2, '2026-09-08 10:00', 'nieudany', 'Za mały otwór'),
  (16, 5,  2, 1, 2, '2026-09-15 10:00', 'nieudany', 'Pęknięcie przy montażu'),
  (17, 6,  2, 1, 2, '2026-09-22 10:00', 'udany',    NULL),
  (18, 6,  2, 3, 3, '2026-10-05 10:00', 'udany',    NULL),
  (19, 6,  2, 1, 2, '2026-10-19 10:00', 'udany',    NULL),
  (20, 10, 1, 3, 2, '2026-09-12 16:00', 'udany',    NULL),
  (21, 10, 1, 3, 2, '2026-09-29 16:00', 'udany',    NULL),
  (22, 10, 2, 1, 3, '2026-10-14 16:00', 'udany',    NULL),
  (23, 10, 1, 3, 2, '2026-10-22 16:00', 'udany',    NULL),
  (24, 13, 2, 2, 3, '2026-10-03 09:00', 'nieudany', 'Przesunięcie warstw'),
  (25, 13, 2, 2, 3, '2026-10-03 14:00', 'udany',    NULL),
  (26, 13, 2, 1, 2, '2026-10-21 09:00', 'udany',    NULL),
  (27, 9,  2, 1, 3, '2026-10-07 10:00', 'udany',    NULL),
  (28, 9,  2, 1, 3, '2026-10-23 10:00', 'udany',    NULL),
  (29, 11, 3, 2, 2, '2026-10-11 10:00', 'nieudany', 'Wypaczenie'),
  (30, 7,  1, 3, 3, '2026-09-30 10:00', 'udany',    NULL),
  (31, 7,  1, 3, 3, '2026-10-15 10:00', 'udany',    NULL),
  (32, 14, 2, 1, 2, '2026-10-24 10:00', 'udany',    NULL);

-- Wersje sprawdzone wydrukiem testowym (każda ma co najmniej jeden udany wydruk)
INSERT INTO weryfikacja_wersji (wersja_pliku_id, zweryfikowal_id, data_weryfikacji, uwagi) VALUES
  (2,  1, '2026-09-03 12:00', 'Pasuje bez poprawek'),
  (3,  1, '2026-09-05 16:00', NULL),
  (6,  1, '2026-09-22 12:00', NULL),
  (9,  1, '2026-10-07 12:00', NULL),
  (13, 1, '2026-10-03 15:00', NULL);

INSERT INTO zdjecie (wydruk_id, sciezka_pliku, opis) VALUES
  (2,  'zdjecia/wydruk_2.jpg',  'Klips po montażu'),
  (10, 'zdjecia/wydruk_10.jpg', NULL),
  (17, 'zdjecia/wydruk_17.jpg', 'Uchwyt w konsoli');

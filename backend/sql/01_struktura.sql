-- ============================================================================
--  Katalog modeli 3D części samochodowych - skrypt tworzący bazę danych
--  Baza: MySQL 8.0 lub nowszy
--
--  Jak uruchomić:
--    a) z backendu:      python -m narzedzia.utworz_baze   (patrz README)
--    b) w MySQL Workbench: File -> Open SQL Script... -> ikona błyskawicy
--
--  Nazwy ograniczeń (zasad) w skrypcie:
--    pk_...  klucz główny (primary key)
--    fk_...  klucz obcy, czyli odnośnik do innej tabeli (foreign key)
--    uq_...  wartość bez powtórzeń (unique)
--    chk_... sprawdzenie warunku, np. zakresu liczb (check)
--
--  Każda tabela ma trzy kolumny wymagane przez prowadzącego:
--    created_at - kiedy dodano wiersz (wpisywane automatycznie)
--    updated_at - kiedy ostatnio zmieniono wiersz (aktualizowane automatycznie)
--    is_active  - czy wiersz jest aktywny; zamiast usuwać wiersz,
--                 ustawiamy tu FALSE, żeby nie zgubić historii
--
--  Zmiany względem etapu 2:
--    - widok v_katalog_czesci ma dodatkowo kolumny kategoria_id i wersja_id
--      (potrzebne do filtrowania po kategorii i do pobierania pliku),
--    - procedura dodaj_wersje_pliku przyjmuje komentarz do wersji.
-- ============================================================================

-- UWAGA: poniższa linia usuwa bazę o tej nazwie, jeśli już istnieje.
-- Dzięki temu skrypt można uruchamiać wielokrotnie od zera.
DROP DATABASE IF EXISTS katalog_modeli_3d;

CREATE DATABASE katalog_modeli_3d
  CHARACTER SET utf8mb4          -- obsługa polskich znaków
  COLLATE utf8mb4_polish_ci;     -- sortowanie według polskiego alfabetu

USE katalog_modeli_3d;


-- ============================================================================
--  UŻYTKOWNICY
-- ============================================================================

CREATE TABLE rola (
  id          INT          NOT NULL AUTO_INCREMENT,
  nazwa       VARCHAR(50)  NOT NULL,
  created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_rola       PRIMARY KEY (id),
  CONSTRAINT uq_rola_nazwa UNIQUE (nazwa)
) COMMENT = 'Rodzaje kont: operator druku, projektant, administrator.';


CREATE TABLE uzytkownik (
  id          INT           NOT NULL AUTO_INCREMENT,
  login       VARCHAR(50)   NOT NULL,
  haslo       VARCHAR(255)  NOT NULL COMMENT 'Skrót hasła (bcrypt), nigdy samo hasło',
  imie        VARCHAR(50)   NOT NULL,
  nazwisko    VARCHAR(80)   NOT NULL,
  email       VARCHAR(120)  NULL,
  rola_id     INT           NOT NULL,
  created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_uzytkownik        PRIMARY KEY (id),
  CONSTRAINT uq_uzytkownik_login  UNIQUE (login),
  CONSTRAINT uq_uzytkownik_email  UNIQUE (email),
  CONSTRAINT chk_uzytkownik_login CHECK (CHAR_LENGTH(login) >= 3),
  CONSTRAINT chk_uzytkownik_email CHECK (email IS NULL OR email LIKE '%_@_%._%'),
  CONSTRAINT fk_uzytkownik_rola   FOREIGN KEY (rola_id) REFERENCES rola (id)
) COMMENT = 'Konta pracowników firmy; każdy pracownik ma jedną rolę.';


-- ============================================================================
--  DANE POMOCNICZE (słowniki utrzymywane przez administratora)
-- ============================================================================

CREATE TABLE kategoria (
  id          INT           NOT NULL AUTO_INCREMENT,
  nazwa       VARCHAR(80)   NOT NULL,
  opis        VARCHAR(500)  NULL,
  created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_kategoria        PRIMARY KEY (id),
  CONSTRAINT uq_kategoria_nazwa  UNIQUE (nazwa),
  CONSTRAINT chk_kategoria_nazwa CHECK (TRIM(nazwa) <> '')
) COMMENT = 'Kategorie części, np. Wnętrze, Mocowania, Zaślepki.';


CREATE TABLE material (
  id          INT           NOT NULL AUTO_INCREMENT,
  nazwa       VARCHAR(50)   NOT NULL,
  opis        VARCHAR(500)  NULL,
  created_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_material        PRIMARY KEY (id),
  CONSTRAINT uq_material_nazwa  UNIQUE (nazwa),
  CONSTRAINT chk_material_nazwa CHECK (TRIM(nazwa) <> '')
) COMMENT = 'Materiały do druku, np. PLA, PETG, ASA.';


CREATE TABLE drukarka (
  id                INT           NOT NULL AUTO_INCREMENT,
  nazwa             VARCHAR(80)   NOT NULL COMMENT 'Nazwa w firmie, np. Drukarka 1',
  model_urzadzenia  VARCHAR(120)  NULL     COMMENT 'Producent i model drukarki',
  created_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active         BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_drukarka       PRIMARY KEY (id),
  CONSTRAINT uq_drukarka_nazwa UNIQUE (nazwa)
) COMMENT = 'Drukarki 3D używane w firmie.';


-- ============================================================================
--  POJAZDY: marka -> model -> generacja
-- ============================================================================

CREATE TABLE marka (
  id          INT          NOT NULL AUTO_INCREMENT,
  nazwa       VARCHAR(60)  NOT NULL,
  created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_marka        PRIMARY KEY (id),
  CONSTRAINT uq_marka_nazwa  UNIQUE (nazwa),
  CONSTRAINT chk_marka_nazwa CHECK (TRIM(nazwa) <> '')
) COMMENT = 'Marki pojazdów, np. Volkswagen, BMW.';


CREATE TABLE model_pojazdu (
  id          INT          NOT NULL AUTO_INCREMENT,
  marka_id    INT          NOT NULL,
  nazwa       VARCHAR(60)  NOT NULL,
  created_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_model_pojazdu        PRIMARY KEY (id),
  -- ta sama nazwa modelu może wystąpić u różnych marek, ale nie dwa razy w jednej
  CONSTRAINT uq_model_pojazdu_nazwa  UNIQUE (marka_id, nazwa),
  CONSTRAINT fk_model_pojazdu_marka  FOREIGN KEY (marka_id) REFERENCES marka (id)
) COMMENT = 'Modele pojazdów, np. Golf, Passat; każdy należy do jednej marki.';


CREATE TABLE generacja (
  id                INT          NOT NULL AUTO_INCREMENT,
  model_pojazdu_id  INT          NOT NULL,
  oznaczenie        VARCHAR(30)  NOT NULL COMMENT 'Np. V, B6, Mk7',
  rok_od            SMALLINT     NOT NULL,
  rok_do            SMALLINT     NULL     COMMENT 'Puste, jeśli model jest nadal produkowany',
  created_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_generacja             PRIMARY KEY (id),
  CONSTRAINT uq_generacja_oznaczenie  UNIQUE (model_pojazdu_id, oznaczenie),
  CONSTRAINT chk_generacja_rok_od     CHECK (rok_od BETWEEN 1900 AND 2100),
  CONSTRAINT chk_generacja_lata       CHECK (rok_do IS NULL OR rok_do >= rok_od),
  CONSTRAINT fk_generacja_model       FOREIGN KEY (model_pojazdu_id) REFERENCES model_pojazdu (id)
) COMMENT = 'Generacje modeli z latami produkcji, np. Golf V 2003-2008.';


-- ============================================================================
--  KATALOG CZĘŚCI
-- ============================================================================

CREATE TABLE czesc (
  id            INT            NOT NULL AUTO_INCREMENT,
  nazwa         VARCHAR(150)   NOT NULL,
  opis          VARCHAR(2000)  NULL,
  kategoria_id  INT            NOT NULL,
  autor_id      INT            NOT NULL COMMENT 'Pracownik, który dodał model',
  created_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active     BOOLEAN        NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_czesc           PRIMARY KEY (id),
  CONSTRAINT chk_czesc_nazwa    CHECK (TRIM(nazwa) <> ''),
  CONSTRAINT fk_czesc_kategoria FOREIGN KEY (kategoria_id) REFERENCES kategoria (id),
  CONSTRAINT fk_czesc_autor     FOREIGN KEY (autor_id)     REFERENCES uzytkownik (id)
) COMMENT = 'Modele 3D części samochodowych - centralna tabela katalogu.';


CREATE TABLE wersja_pliku (
  id             INT           NOT NULL AUTO_INCREMENT,
  czesc_id       INT           NOT NULL,
  numer_wersji   INT           NOT NULL,
  sciezka_pliku  VARCHAR(500)  NOT NULL COMMENT 'Miejsce pliku na dysku serwera (względem katalogu plików)',
  format_pliku   VARCHAR(10)   NOT NULL,
  komentarz      VARCHAR(500)  NULL,
  autor_id       INT           NOT NULL,
  czy_aktualna   BOOLEAN       NOT NULL DEFAULT FALSE,
  -- Kolumna wyliczana automatycznie przez bazę: dla wersji aktualnej zawiera
  -- numer części, dla pozostałych jest pusta (NULL). Reguła "bez powtórzeń"
  -- na tej kolumnie pilnuje, żeby każda część miała najwyżej jedną aktualną
  -- wersję. Puste wartości mogą się powtarzać, więc archiwalnych wersji
  -- może być dowolnie dużo.
  aktualna_dla_czesci INT GENERATED ALWAYS AS (IF(czy_aktualna, czesc_id, NULL)) STORED,
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_wersja_pliku           PRIMARY KEY (id),
  CONSTRAINT uq_wersja_pliku_numer     UNIQUE (czesc_id, numer_wersji),
  CONSTRAINT uq_wersja_pliku_aktualna  UNIQUE (aktualna_dla_czesci),
  CONSTRAINT chk_wersja_pliku_numer    CHECK (numer_wersji > 0),
  CONSTRAINT chk_wersja_pliku_format   CHECK (format_pliku IN ('STL', '3MF')),
  CONSTRAINT fk_wersja_pliku_czesc     FOREIGN KEY (czesc_id) REFERENCES czesc (id),
  CONSTRAINT fk_wersja_pliku_autor     FOREIGN KEY (autor_id) REFERENCES uzytkownik (id)
) COMMENT = 'Kolejne wersje pliku modelu; dokładnie jedna wersja części jest aktualna.';


-- Tabela łącząca: powiązanie WIELE DO WIELU między częściami a generacjami aut.
-- Każdy wiersz to jedna para "ta część pasuje do tej generacji".
CREATE TABLE czesc_generacja (
  czesc_id      INT       NOT NULL,
  generacja_id  INT       NOT NULL,
  created_at    DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at    DATETIME  NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active     BOOLEAN   NOT NULL DEFAULT TRUE,
  -- kluczem głównym jest sama para, więc tej samej pary nie da się dodać dwa razy
  CONSTRAINT pk_czesc_generacja           PRIMARY KEY (czesc_id, generacja_id),
  CONSTRAINT fk_czesc_generacja_czesc     FOREIGN KEY (czesc_id)     REFERENCES czesc (id),
  CONSTRAINT fk_czesc_generacja_generacja FOREIGN KEY (generacja_id) REFERENCES generacja (id)
) COMMENT = 'Dopasowanie części do generacji pojazdów (wiele do wielu).';


CREATE TABLE profil_druku (
  id                INT            NOT NULL AUTO_INCREMENT,
  czesc_id          INT            NOT NULL,
  material_id       INT            NOT NULL,
  temp_dyszy        SMALLINT       NOT NULL COMMENT 'Stopnie Celsjusza',
  temp_stolu        SMALLINT       NOT NULL COMMENT 'Stopnie Celsjusza',
  wysokosc_warstwy  DECIMAL(3,2)   NOT NULL COMMENT 'Milimetry',
  wypelnienie       TINYINT        NOT NULL COMMENT 'Procent',
  nawiew            TINYINT        NOT NULL COMMENT 'Procent',
  uwagi             VARCHAR(1000)  NULL,
  created_at        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active         BOOLEAN        NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_profil_druku              PRIMARY KEY (id),
  -- jeden zestaw ustawień dla danej części i danego materiału
  CONSTRAINT uq_profil_druku_czesc_mat    UNIQUE (czesc_id, material_id),
  CONSTRAINT chk_profil_druku_dysza       CHECK (temp_dyszy BETWEEN 150 AND 350),
  CONSTRAINT chk_profil_druku_stol        CHECK (temp_stolu BETWEEN 0 AND 150),
  CONSTRAINT chk_profil_druku_warstwa     CHECK (wysokosc_warstwy BETWEEN 0.05 AND 1.00),
  CONSTRAINT chk_profil_druku_wypelnienie CHECK (wypelnienie BETWEEN 0 AND 100),
  CONSTRAINT chk_profil_druku_nawiew      CHECK (nawiew BETWEEN 0 AND 100),
  CONSTRAINT fk_profil_druku_czesc        FOREIGN KEY (czesc_id)    REFERENCES czesc (id),
  CONSTRAINT fk_profil_druku_material     FOREIGN KEY (material_id) REFERENCES material (id)
) COMMENT = 'Zalecane ustawienia druku części dla danego materiału.';


-- ============================================================================
--  WYDRUKI
-- ============================================================================

-- Tabela nie ma kolumny "czesc_id": część wynika z wersji pliku
-- (wydruk -> wersja -> część), więc zapisanie jej drugi raz byłoby
-- niezgodne z trzecią postacią normalną.
CREATE TABLE wydruk (
  id               INT            NOT NULL AUTO_INCREMENT,
  wersja_pliku_id  INT            NOT NULL,
  material_id      INT            NOT NULL,
  drukarka_id      INT            NOT NULL,
  operator_id      INT            NOT NULL COMMENT 'Pracownik, który wykonał wydruk',
  data_wydruku     DATETIME       NOT NULL,
  wynik            VARCHAR(10)    NOT NULL,
  uwagi            VARCHAR(1000)  NULL,
  created_at       DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active        BOOLEAN        NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_wydruk           PRIMARY KEY (id),
  CONSTRAINT chk_wydruk_wynik    CHECK (wynik IN ('udany', 'nieudany')),
  -- indeks przyspiesza zestawienia wydruków z wybranego okresu
  -- (tabela wydruk będzie największą tabelą w bazie)
  INDEX idx_wydruk_data (data_wydruku),
  CONSTRAINT fk_wydruk_wersja    FOREIGN KEY (wersja_pliku_id) REFERENCES wersja_pliku (id),
  CONSTRAINT fk_wydruk_material  FOREIGN KEY (material_id)     REFERENCES material (id),
  CONSTRAINT fk_wydruk_drukarka  FOREIGN KEY (drukarka_id)     REFERENCES drukarka (id),
  CONSTRAINT fk_wydruk_operator  FOREIGN KEY (operator_id)     REFERENCES uzytkownik (id)
) COMMENT = 'Rejestr wykonanych wydruków wraz z wynikiem.';


-- Powiązanie JEDEN DO JEDNEGO z tabelą wersja_pliku: reguła "bez powtórzeń"
-- na wersja_pliku_id sprawia, że jedna wersja ma najwyżej jedną weryfikację.
CREATE TABLE weryfikacja_wersji (
  id                INT            NOT NULL AUTO_INCREMENT,
  wersja_pliku_id   INT            NOT NULL,
  zweryfikowal_id   INT            NOT NULL COMMENT 'Pracownik, który potwierdził wersję',
  data_weryfikacji  DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  uwagi             VARCHAR(1000)  NULL,
  created_at        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at        DATETIME       NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active         BOOLEAN        NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_weryfikacja_wersji           PRIMARY KEY (id),
  CONSTRAINT uq_weryfikacja_wersji_wersja    UNIQUE (wersja_pliku_id),
  CONSTRAINT fk_weryfikacja_wersji_wersja    FOREIGN KEY (wersja_pliku_id) REFERENCES wersja_pliku (id),
  CONSTRAINT fk_weryfikacja_wersji_osoba     FOREIGN KEY (zweryfikowal_id) REFERENCES uzytkownik (id)
) COMMENT = 'Potwierdzenie, że wersja pliku została sprawdzona wydrukiem testowym.';


-- Tabela opcjonalna (wymaganie 12, priorytet "mógłby").
CREATE TABLE zdjecie (
  id             INT           NOT NULL AUTO_INCREMENT,
  wydruk_id      INT           NOT NULL,
  sciezka_pliku  VARCHAR(500)  NOT NULL,
  opis           VARCHAR(500)  NULL,
  created_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  is_active      BOOLEAN       NOT NULL DEFAULT TRUE,
  CONSTRAINT pk_zdjecie         PRIMARY KEY (id),
  CONSTRAINT fk_zdjecie_wydruk  FOREIGN KEY (wydruk_id) REFERENCES wydruk (id)
) COMMENT = 'Zdjęcia gotowych wydruków.';


-- ============================================================================
--  WIDOK
--  Widok to zapisane zapytanie, z którego korzysta się jak z tabeli.
-- ============================================================================

-- Karta części w katalogu: część + kategoria + aktualna wersja pliku
-- + informacja, czy ta wersja jest sprawdzona wydrukiem testowym.
-- Z widoku korzysta wyszukiwanie części (operacja 1, GET /czesci).
CREATE VIEW v_katalog_czesci AS
SELECT
  c.id                              AS czesc_id,
  c.nazwa                           AS czesc,
  c.kategoria_id                    AS kategoria_id,
  k.nazwa                           AS kategoria,
  w.id                              AS wersja_id,
  w.numer_wersji                    AS aktualna_wersja,
  IF(wer.id IS NULL, 'nie', 'tak')  AS sprawdzona
FROM czesc c
  JOIN kategoria    k ON k.id = c.kategoria_id
  JOIN wersja_pliku w ON w.czesc_id = c.id AND w.czy_aktualna
  LEFT JOIN weryfikacja_wersji wer ON wer.wersja_pliku_id = w.id AND wer.is_active
WHERE c.is_active;


-- ============================================================================
--  PROCEDURA
--  Procedura to zapisana w bazie operacja z kilku kroków,
--  wywoływana jednym poleceniem CALL.
-- ============================================================================

DELIMITER //

-- Dodanie nowej wersji pliku (wymaganie 02, operacja 3) - transakcja:
-- 1) dotychczasowa wersja przestaje być aktualna,
-- 2) nowa wersja (numer o 1 większy) staje się aktualna.
-- Jeśli którykolwiek krok się nie uda, wszystko jest cofane
-- i dotychczasowa wersja pozostaje aktualna.
CREATE PROCEDURE dodaj_wersje_pliku(
  IN p_czesc_id   INT,
  IN p_sciezka    VARCHAR(500),
  IN p_format     VARCHAR(10),
  IN p_komentarz  VARCHAR(500),
  IN p_autor_id   INT
)
BEGIN
  DECLARE EXIT HANDLER FOR SQLEXCEPTION
  BEGIN
    ROLLBACK;   -- błąd na dowolnym kroku: cofnij wszystkie zmiany
    RESIGNAL;   -- i przekaż błąd do aplikacji
  END;

  START TRANSACTION;

  UPDATE wersja_pliku
  SET czy_aktualna = FALSE
  WHERE czesc_id = p_czesc_id AND czy_aktualna;

  INSERT INTO wersja_pliku
    (czesc_id, numer_wersji, sciezka_pliku, format_pliku, komentarz, autor_id, czy_aktualna)
  SELECT p_czesc_id, COALESCE(MAX(numer_wersji), 0) + 1, p_sciezka, p_format, p_komentarz, p_autor_id, TRUE
  FROM wersja_pliku
  WHERE czesc_id = p_czesc_id;

  COMMIT;
END //

DELIMITER ;

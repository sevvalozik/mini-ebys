-- =====================================================================
--  Mini EBYS - Elektronik Belge Yönetim Sistemi (Prototip)
--  Veritabanı Şeması
--  Örnek Kamu Kurumu - Bilgi İşlem Birimi (Staj Projesi)
-- =====================================================================

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------------
-- Birim (Departman) tablosu - kurumsal birim hiyerarşisi
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS birim;
CREATE TABLE birim (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ad          TEXT NOT NULL UNIQUE,
    kod         TEXT UNIQUE,
    ust_birim_id INTEGER REFERENCES birim(id)
);

-- ---------------------------------------------------------------------
-- Rol tablosu - Memur, Birim Amiri, Admin, İzleyici ...
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS rol;
CREATE TABLE rol (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    ad       TEXT NOT NULL UNIQUE,
    aciklama TEXT
);

-- ---------------------------------------------------------------------
-- Yetki tablosu - sistemdeki her bir işlem izni
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS yetki;
CREATE TABLE yetki (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    kod      TEXT NOT NULL UNIQUE,   -- örn: belge_olustur
    ad       TEXT NOT NULL,          -- örn: Belge Oluşturma
    grup     TEXT                    -- örn: Belge, Yönetim
);

-- ---------------------------------------------------------------------
-- Rol-Yetki eşleştirmesi (çoktan-çoğa) - yetkilendirme matrisi
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS rol_yetki;
CREATE TABLE rol_yetki (
    rol_id   INTEGER NOT NULL REFERENCES rol(id) ON DELETE CASCADE,
    yetki_id INTEGER NOT NULL REFERENCES yetki(id) ON DELETE CASCADE,
    PRIMARY KEY (rol_id, yetki_id)
);

-- ---------------------------------------------------------------------
-- Kullanıcı tablosu
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS kullanici;
CREATE TABLE kullanici (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_adi    TEXT NOT NULL UNIQUE,
    ad_soyad         TEXT NOT NULL,
    parola_hash      TEXT NOT NULL,
    rol_id           INTEGER REFERENCES rol(id),
    birim_id         INTEGER REFERENCES birim(id),
    aktif            INTEGER NOT NULL DEFAULT 1,
    olusturma_tarihi TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- Belge (Evrak) tablosu
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS belge;
CREATE TABLE belge (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    evrak_no         TEXT NOT NULL UNIQUE,
    konu             TEXT NOT NULL,
    icerik           TEXT,
    tur              TEXT NOT NULL DEFAULT 'ic',       -- gelen / giden / ic
    durum            TEXT NOT NULL DEFAULT 'taslak',   -- taslak / onayda / onaylandi / reddedildi / arsiv
    gizlilik         TEXT NOT NULL DEFAULT 'normal',   -- normal / gizli
    olusturan_id     INTEGER NOT NULL REFERENCES kullanici(id),
    birim_id         INTEGER REFERENCES birim(id),
    dosya_yolu       TEXT,
    olusturma_tarihi TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- Havale (Yönlendirme) tablosu
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS havale;
CREATE TABLE havale (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    belge_id         INTEGER NOT NULL REFERENCES belge(id) ON DELETE CASCADE,
    gonderen_id      INTEGER NOT NULL REFERENCES kullanici(id),
    alan_birim_id    INTEGER REFERENCES birim(id),
    alan_kullanici_id INTEGER REFERENCES kullanici(id),
    aciklama         TEXT,
    tarih            TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- Onay (Paraf/İmza) tablosu
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS onay;
CREATE TABLE onay (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    belge_id     INTEGER NOT NULL REFERENCES belge(id) ON DELETE CASCADE,
    onaylayan_id INTEGER NOT NULL REFERENCES kullanici(id),
    durum        TEXT NOT NULL,   -- onaylandi / reddedildi
    aciklama     TEXT,
    tarih        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- İşlem geçmişi / Log (denetim izi) tablosu
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS log;
CREATE TABLE log (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_id INTEGER REFERENCES kullanici(id),
    islem        TEXT NOT NULL,
    detay        TEXT,
    tarih        TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- ---------------------------------------------------------------------
-- Talep / Arıza (ISAY benzeri) tablosu
-- Bilgi İşlem birimine düşen arıza ve taleplerin takibi
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS talep;
CREATE TABLE talep (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    baslik           TEXT NOT NULL,
    aciklama         TEXT,
    kategori         TEXT NOT NULL DEFAULT 'diger',   -- donanim/yazilim/ag/yazici/diger
    oncelik          TEXT NOT NULL DEFAULT 'orta',    -- dusuk/orta/yuksek
    durum            TEXT NOT NULL DEFAULT 'yeni',    -- yeni/atandi/cozuldu/kapandi
    acan_id          INTEGER NOT NULL REFERENCES kullanici(id),
    atanan_id        INTEGER REFERENCES kullanici(id),
    birim_id         INTEGER REFERENCES birim(id),
    cozum_notu       TEXT,
    olusturma_tarihi TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    cozum_tarihi     TEXT
);

-- ---------------------------------------------------------------------
-- E-İmza / Sertifika takip tablosu
-- Personelin elektronik imza sertifikalarının geçerlilik takibi
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS sertifika;
CREATE TABLE sertifika (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    kullanici_id      INTEGER REFERENCES kullanici(id),
    personel_ad       TEXT NOT NULL,
    sertifika_tipi    TEXT NOT NULL DEFAULT 'nitelikli',  -- nitelikli / muhur
    seri_no           TEXT,
    veren_kurum       TEXT DEFAULT 'Kamu SM',
    baslangic_tarihi  TEXT,
    bitis_tarihi      TEXT NOT NULL,
    aciklama          TEXT
);

-- ---------------------------------------------------------------------
-- Uzaktan Destek kayıt tablosu
-- Personele / ilçelere verilen uzaktan teknik destek kayıtları
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS uzaktan_destek;
CREATE TABLE uzaktan_destek (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    personel_ad    TEXT NOT NULL,
    lokasyon       TEXT,                 -- birim veya ilçe adı
    ip_adresi      TEXT,
    konu           TEXT NOT NULL,
    aciklama       TEXT,
    talep_id       INTEGER REFERENCES talep(id),  -- ilişkili arıza kaydı (opsiyonel)
    destek_veren_id INTEGER REFERENCES kullanici(id),
    sure_dk        INTEGER,
    tarih          TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

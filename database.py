"""
Veritabanı bağlantı ve yardımcı fonksiyonları.
SQLite kullanılarak isteğe (request) bağlı bağlantı yönetimi sağlanır.
"""
import sqlite3
from flask import g, current_app


def baglanti_al():
    """İstek boyunca tekil (singleton) bir veritabanı bağlantısı döndürür."""
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["VERITABANI"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        # Sonuçlara sütun adıyla erişebilmek için Row fabrikası
        g.db.row_factory = sqlite3.Row
        # Yabancı anahtar kısıtlarını etkinleştir
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def baglanti_kapat(e=None):
    """İstek sonunda açık bağlantıyı kapatır."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def sorgula(sql, parametreler=(), tek=False):
    """SELECT sorgusu çalıştırır ve sonuçları döndürür."""
    imlec = baglanti_al().execute(sql, parametreler)
    satirlar = imlec.fetchall()
    imlec.close()
    return (satirlar[0] if satirlar else None) if tek else satirlar


def calistir(sql, parametreler=()):
    """INSERT/UPDATE/DELETE çalıştırır, değişikliği kaydeder ve son id'yi döndürür."""
    db = baglanti_al()
    imlec = db.execute(sql, parametreler)
    db.commit()
    son_id = imlec.lastrowid
    imlec.close()
    return son_id


def veritabanini_baslat(app):
    """schema.sql dosyasını çalıştırarak tabloları oluşturur."""
    with app.app_context():
        db = sqlite3.connect(app.config["VERITABANI"])
        with app.open_resource("schema.sql", mode="r") as f:
            db.executescript(f.read())
        db.commit()
        db.close()


def uygulamaya_kaydet(app):
    """Uygulama kapanırken bağlantıyı kapatacak kancayı (teardown) ekler."""
    app.teardown_appcontext(baglanti_kapat)

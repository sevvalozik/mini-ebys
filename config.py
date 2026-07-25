"""
Uygulama yapılandırma ayarları.
Mini EBYS - Örnek Kamu Kurumu Bilgi İşlem Birimi (Staj Projesi)
"""
import os

# Proje kök dizini
TEMEL_DIZIN = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Oturum güvenliği için gizli anahtar
    SECRET_KEY = os.environ.get("SECRET_KEY", "ornek-kurum-ebys-prototip-gizli-anahtar")

    # SQLite veritabanı dosyasının yolu (konteyner/sunucu ortamında env ile değiştirilebilir)
    VERITABANI = os.environ.get("VERITABANI", os.path.join(TEMEL_DIZIN, "ebys.db"))

    # Yüklenen belge dosyalarının saklanacağı dizin (env ile değiştirilebilir)
    YUKLEME_DIZINI = os.environ.get("YUKLEME_DIZINI", os.path.join(TEMEL_DIZIN, "uploads"))

    # İzin verilen dosya uzantıları
    IZINLI_UZANTILAR = {"pdf", "doc", "docx", "jpg", "jpeg", "png"}

    # Maksimum dosya boyutu (16 MB)
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024

"""
Genel yardımcı fonksiyonlar: log kaydı, evrak numarası üretimi, dosya kontrolü.
"""
from datetime import datetime
from flask import current_app
from database import calistir, sorgula


def log_kaydet(kullanici_id, islem, detay=""):
    """Sistemdeki her önemli işlemi denetim izi (audit trail) olarak kaydeder."""
    calistir(
        "INSERT INTO log (kullanici_id, islem, detay) VALUES (?, ?, ?)",
        (kullanici_id, islem, detay),
    )


def evrak_no_uret():
    """
    Otomatik evrak numarası üretir.
    Biçim: YIL-SIRA (örn: 2026-000042)
    O yıl içindeki en yüksek sıra numarasını bulup bir artırır.
    """
    yil = datetime.now().year
    onek = f"{yil}-"
    son = sorgula(
        "SELECT evrak_no FROM belge WHERE evrak_no LIKE ? ORDER BY id DESC LIMIT 1",
        (onek + "%",),
        tek=True,
    )
    if son:
        try:
            sira = int(son["evrak_no"].split("-")[1]) + 1
        except (IndexError, ValueError):
            sira = 1
    else:
        sira = 1
    return f"{yil}-{sira:06d}"


def dosya_izinli_mi(dosya_adi):
    """Yüklenen dosyanın uzantısının izinli olup olmadığını kontrol eder."""
    if "." not in dosya_adi:
        return False
    uzanti = dosya_adi.rsplit(".", 1)[1].lower()
    return uzanti in current_app.config["IZINLI_UZANTILAR"]


# Belge durumlarının kullanıcıya gösterilecek Türkçe etiketleri ve renk sınıfları
DURUM_ETIKET = {
    "taslak":     ("Taslak", "durum-taslak"),
    "onayda":     ("Onay Bekliyor", "durum-onayda"),
    "onaylandi":  ("Onaylandı", "durum-onaylandi"),
    "reddedildi": ("Reddedildi", "durum-reddedildi"),
    "arsiv":      ("Arşivlendi", "durum-arsiv"),
}

TUR_ETIKET = {
    "gelen": "Gelen Evrak",
    "giden": "Giden Evrak",
    "ic":    "İç Yazışma",
}

# --- Talep / Arıza modülü etiketleri ---
TALEP_DURUM = {
    "yeni":    ("Yeni", "durum-taslak"),
    "atandi":  ("Atandı", "durum-onayda"),
    "cozuldu": ("Çözüldü", "durum-onaylandi"),
    "kapandi": ("Kapandı", "durum-arsiv"),
}

TALEP_KATEGORI = {
    "donanim": "Donanım",
    "yazilim": "Yazılım",
    "ag":      "Ağ / İnternet",
    "yazici":  "Yazıcı",
    "diger":   "Diğer",
}

TALEP_ONCELIK = {
    "dusuk":  ("Düşük", "durum-arsiv"),
    "orta":   ("Orta", "durum-onayda"),
    "yuksek": ("Yüksek", "durum-reddedildi"),
}

SERTIFIKA_TIP = {
    "nitelikli": "Nitelikli Elektronik Sertifika",
    "muhur":     "Elektronik Mühür",
}

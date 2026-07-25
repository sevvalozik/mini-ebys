"""
Veritabanını oluşturur ve örnek (demo) verilerle doldurur.
Kullanım:  python seed.py

Oluşturulan demo hesaplar (parola hepsinde: 1234):
    admin     -> Sistem Yöneticisi (tüm yetkiler)
    amir      -> Birim Amiri (belge + onay)
    memur     -> Memur (belge oluşturma/havale)
    izleyici  -> İzleyici (yalnızca görüntüleme)
"""
import sqlite3
from werkzeug.security import generate_password_hash
from config import Config
import database
from app import app


# --- Yetki tanımları: (kod, ad, grup) ---
YETKILER = [
    ("belge_goruntule", "Belge Görüntüleme", "Belge"),
    ("belge_olustur",   "Belge Oluşturma", "Belge"),
    ("belge_havale",    "Belge Havale Etme", "Belge"),
    ("belge_onayla",    "Belge Onaylama/Reddetme", "Belge"),
    ("rapor_goruntule", "Rapor Görüntüleme", "Belge"),
    ("talep_goruntule", "Talep/Arıza Görüntüleme", "Talep/Arıza"),
    ("talep_olustur",   "Talep/Arıza Oluşturma", "Talep/Arıza"),
    ("talep_yonet",     "Talep/Arıza Atama ve Çözme", "Talep/Arıza"),
    ("sertifika_goruntule", "E-İmza Sertifika Görüntüleme", "E-İmza"),
    ("sertifika_yonet", "E-İmza Sertifika Yönetimi", "E-İmza"),
    ("destek_goruntule", "Uzaktan Destek Görüntüleme", "Uzaktan Destek"),
    ("destek_yonet",    "Uzaktan Destek Kaydı", "Uzaktan Destek"),
    ("kullanici_yonet", "Kullanıcı Yönetimi", "Yönetim"),
    ("rol_yonet",       "Rol ve Yetki Yönetimi", "Yönetim"),
    ("birim_yonet",     "Birim Yönetimi", "Yönetim"),
    ("log_goruntule",   "İşlem Geçmişi Görüntüleme", "Yönetim"),
]

# --- Rol -> yetki kodu eşleşmesi ---
ROL_YETKI = {
    "Sistem Yöneticisi": [y[0] for y in YETKILER],  # tüm yetkiler
    "Birim Amiri": ["belge_goruntule", "belge_olustur", "belge_havale",
                    "belge_onayla", "rapor_goruntule",
                    "talep_goruntule", "talep_olustur", "talep_yonet",
                    "sertifika_goruntule", "sertifika_yonet",
                    "destek_goruntule", "destek_yonet"],
    "Memur": ["belge_goruntule", "belge_olustur", "belge_havale",
              "talep_goruntule", "talep_olustur", "destek_goruntule"],
    "İzleyici": ["belge_goruntule", "rapor_goruntule",
                 "talep_goruntule", "sertifika_goruntule", "destek_goruntule"],
}

ROL_ACIKLAMA = {
    "Sistem Yöneticisi": "Tüm modüllere ve yönetim işlemlerine erişebilir.",
    "Birim Amiri": "Belge oluşturur, havale eder ve onaylar.",
    "Memur": "Belge oluşturur ve havale eder.",
    "İzleyici": "Yalnızca belge ve raporları görüntüler.",
}

BIRIMLER = [
    ("Kurum Makamı", "VLK", None),
    ("Bilgi İşlem Şube Müdürlüğü", "BIM", 1),
    ("İl Yazı İşleri Müdürlüğü", "YZI", 1),
    ("İl Nüfus ve Vatandaşlık Müdürlüğü", "NVI", 1),
    ("İnsan Kaynakları Şube Müdürlüğü", "IKY", 1),
]

# (kullanici_adi, ad_soyad, rol_adi, birim_kod)
KULLANICILAR = [
    ("admin",    "Sistem Yöneticisi", "Sistem Yöneticisi", "BIM"),
    ("amir",     "Mehmet Yılmaz",     "Birim Amiri",       "YZI"),
    ("memur",    "Ayşe Demir",        "Memur",             "YZI"),
    ("izleyici", "Fatma Kaya",        "İzleyici",          "NVI"),
]

# Örnek belgeler: (konu, icerik, tur, durum, olusturan_kadi, birim_kod)
BELGELER = [
    ("Personel Görevlendirme Yazısı", "İl genelinde yapılacak denetim için personel görevlendirmesi.", "ic", "onaylandi", "memur", "YZI"),
    ("Bilgi İşlem Altyapı Güncellemesi", "Sunucu ve ağ altyapısının güncellenmesine ilişkin talep.", "ic", "onayda", "memur", "BIM"),
    ("Gelen Dilekçe - Adres Değişikliği", "Vatandaş adres değişikliği talebi.", "gelen", "taslak", "memur", "NVI"),
    ("Resmi Yazı - Bakanlık Bilgilendirme", "İçişleri Bakanlığından gelen bilgilendirme yazısı.", "gelen", "onaylandi", "amir", "YZI"),
    ("Giden Yazı - Faaliyet Raporu", "Aylık faaliyet raporunun ilgili birime gönderilmesi.", "giden", "onayda", "amir", "YZI"),
    ("İzin Talep Formu", "Yıllık izin talebine ilişkin form.", "ic", "reddedildi", "memur", "IKY"),
]

# Örnek talep/arıza kayıtları: (baslik, aciklama, kategori, oncelik, durum, acan_kadi, atanan_kadi)
TALEPLER = [
    ("Yazıcı çıktı vermiyor", "3. kat yazıcısı kağıt sıkıştırıyor.", "yazici", "orta", "atandi", "memur", "admin"),
    ("İnternet bağlantısı çok yavaş", "Sabahtan beri internet kesik kesik geliyor.", "ag", "yuksek", "yeni", "amir", None),
    ("EBYS'ye giriş yapılamıyor", "Kullanıcı adı parola doğru ama giriş olmuyor.", "yazilim", "yuksek", "cozuldu", "memur", "admin"),
    ("Yeni bilgisayar kurulumu", "Yeni gelen personel için bilgisayar kurulumu gerekiyor.", "donanim", "dusuk", "yeni", "izleyici", None),
    ("E-imza kartı okunmuyor", "İmza atarken kart okuyucu hata veriyor.", "donanim", "orta", "atandi", "amir", "admin"),
]

# Örnek e-imza sertifikaları: (personel_ad, tip, seri_no, bitis, kadi)
SERTIFIKALAR = [
    ("Mehmet Yılmaz", "nitelikli", "TR-2024-118456", "2026-07-20", "amir"),
    ("Ayşe Demir", "nitelikli", "TR-2023-097231", "2026-05-10", "memur"),
    ("Fatma Kaya", "nitelikli", "TR-2025-140988", "2027-03-15", "izleyici"),
    ("Sistem Yöneticisi", "muhur", "TR-2025-150001", "2028-01-10", "admin"),
]

# Örnek uzaktan destek kayıtları: (personel_ad, lokasyon, ip, konu, sure, veren_kadi, talep_no)
# talep_no: TALEPLER listesindeki sıra (1'den başlar); ilişkisiz ise None
DESTEKLER = [
    ("Ali Vural", "Bafra Kaymakamlığı", "10.0.14.52", "Yazıcı sürücüsü kurulumu", 20, "admin", 1),
    ("Zeynep Ak", "İl Yazı İşleri Müdürlüğü", "10.0.2.31", "EBYS eklenti güncellemesi", 15, "admin", 3),
    ("Hasan Çelik", "Çarşamba Kaymakamlığı", "10.0.19.14", "Ağ bağlantısı sorunu", 35, "admin", None),
]


def veri_yukle():
    # 0) Varsa eski veritabanını sil (temiz kurulum)
    import os
    if os.path.exists(Config.VERITABANI):
        os.remove(Config.VERITABANI)

    # 1) Şemayı çalıştırıp tabloları oluştur
    database.veritabanini_baslat(app)

    db = sqlite3.connect(Config.VERITABANI)
    db.execute("PRAGMA foreign_keys = ON")
    imlec = db.cursor()

    # 2) Yetkiler
    for kod, ad, grup in YETKILER:
        imlec.execute("INSERT INTO yetki (kod, ad, grup) VALUES (?, ?, ?)", (kod, ad, grup))

    # 3) Roller + rol_yetki
    for rol_adi, yetki_kodlari in ROL_YETKI.items():
        imlec.execute("INSERT INTO rol (ad, aciklama) VALUES (?, ?)",
                      (rol_adi, ROL_ACIKLAMA[rol_adi]))
        rol_id = imlec.lastrowid
        for kod in yetki_kodlari:
            imlec.execute("SELECT id FROM yetki WHERE kod = ?", (kod,))
            yetki_id = imlec.fetchone()[0]
            imlec.execute("INSERT INTO rol_yetki (rol_id, yetki_id) VALUES (?, ?)",
                          (rol_id, yetki_id))

    # 4) Birimler
    for ad, kod, ust in BIRIMLER:
        imlec.execute("INSERT INTO birim (ad, kod, ust_birim_id) VALUES (?, ?, ?)",
                      (ad, kod, ust))

    def birim_id(kod):
        imlec.execute("SELECT id FROM birim WHERE kod = ?", (kod,))
        return imlec.fetchone()[0]

    def rol_id(ad):
        imlec.execute("SELECT id FROM rol WHERE ad = ?", (ad,))
        return imlec.fetchone()[0]

    # 5) Kullanıcılar
    for kadi, ad_soyad, rol_adi, bkod in KULLANICILAR:
        imlec.execute(
            """INSERT INTO kullanici (kullanici_adi, ad_soyad, parola_hash, rol_id, birim_id)
               VALUES (?, ?, ?, ?, ?)""",
            (kadi, ad_soyad, generate_password_hash("1234"), rol_id(rol_adi), birim_id(bkod)),
        )

    def kullanici_id(kadi):
        imlec.execute("SELECT id FROM kullanici WHERE kullanici_adi = ?", (kadi,))
        return imlec.fetchone()[0]

    # 6) Örnek belgeler
    yil = 2026
    for i, (konu, icerik, tur, durum, kadi, bkod) in enumerate(BELGELER, start=1):
        evrak_no = f"{yil}-{i:06d}"
        imlec.execute(
            """INSERT INTO belge (evrak_no, konu, icerik, tur, durum, olusturan_id, birim_id)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (evrak_no, konu, icerik, tur, durum, kullanici_id(kadi), birim_id(bkod)),
        )

    # 7) Örnek talep/arıza kayıtları
    for baslik, aciklama, kategori, oncelik, durum, acan, atanan in TALEPLER:
        atanan_id = kullanici_id(atanan) if atanan else None
        cozum = "İşlem tamamlandı, sorun giderildi." if durum == "cozuldu" else None
        cozum_t = "datetime('now','localtime')" if durum == "cozuldu" else "NULL"
        imlec.execute(
            f"""INSERT INTO talep (baslik, aciklama, kategori, oncelik, durum,
                                   acan_id, atanan_id, cozum_notu, cozum_tarihi)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, {cozum_t})""",
            (baslik, aciklama, kategori, oncelik, durum,
             kullanici_id(acan), atanan_id, cozum),
        )

    # 8) Örnek e-imza sertifikaları
    for personel_ad, tip, seri, bitis, kadi in SERTIFIKALAR:
        imlec.execute(
            """INSERT INTO sertifika (kullanici_id, personel_ad, sertifika_tipi,
                                      seri_no, veren_kurum, bitis_tarihi)
               VALUES (?, ?, ?, ?, 'Kamu SM', ?)""",
            (kullanici_id(kadi), personel_ad, tip, seri, bitis),
        )

    # 9) Örnek uzaktan destek kayıtları (bazıları arıza kaydına bağlı)
    for personel_ad, lokasyon, ip, konu, sure, veren, talep_no in DESTEKLER:
        imlec.execute(
            """INSERT INTO uzaktan_destek (personel_ad, lokasyon, ip_adresi,
                                           konu, talep_id, destek_veren_id, sure_dk)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (personel_ad, lokasyon, ip, konu, talep_no, kullanici_id(veren), sure),
        )

    db.commit()
    db.close()
    print("Veritabanı oluşturuldu ve örnek verilerle dolduruldu: ebys.db")
    print("Demo hesaplar (parola: 1234): admin, amir, memur, izleyici")


if __name__ == "__main__":
    veri_yukle()

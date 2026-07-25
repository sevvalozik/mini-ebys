"""
E-İmza / Sertifika Takip modülü.
Personelin elektronik imza sertifikalarının geçerlilik tarihlerini takip eder;
süresi yaklaşan sertifikalar için uyarı gösterir.
"""
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import sorgula, calistir
from yetki import yetki_gerekli, aktif_kullanici
from yardimcilar import log_kaydet

sertifika_bp = Blueprint("sertifika", __name__, url_prefix="/sertifika")

UYARI_ESIK_GUN = 30  # bitişine 30 günden az kalanlar "yaklaşıyor" sayılır


def kalan_gun(bitis_str):
    """Bitiş tarihine kalan gün sayısını hesaplar (negatifse süresi dolmuş)."""
    try:
        bitis = datetime.strptime(bitis_str, "%Y-%m-%d").date()
        return (bitis - date.today()).days
    except (ValueError, TypeError):
        return None


@sertifika_bp.route("/")
@yetki_gerekli("sertifika_goruntule")
def liste():
    kayitlar = sorgula(
        """SELECT s.*, k.ad_soyad AS kullanici_ad
           FROM sertifika s LEFT JOIN kullanici k ON s.kullanici_id = k.id
           ORDER BY s.bitis_tarihi ASC"""
    )
    # Her kayıt için kalan gün ve durum sınıfını hesapla
    liste = []
    yaklasan = 0
    dolmus = 0
    for s in kayitlar:
        d = dict(s)
        kg = kalan_gun(s["bitis_tarihi"])
        d["kalan_gun"] = kg
        if kg is None:
            d["durum_sinif"] = ""
            d["durum_yazi"] = "-"
        elif kg < 0:
            d["durum_sinif"] = "durum-reddedildi"; d["durum_yazi"] = "Süresi Doldu"; dolmus += 1
        elif kg <= UYARI_ESIK_GUN:
            d["durum_sinif"] = "durum-onayda"; d["durum_yazi"] = f"{kg} gün kaldı"; yaklasan += 1
        else:
            d["durum_sinif"] = "durum-onaylandi"; d["durum_yazi"] = "Geçerli"
        liste.append(d)
    return render_template("sertifika/liste.html", kayitlar=liste,
                           yaklasan=yaklasan, dolmus=dolmus, esik=UYARI_ESIK_GUN)


@sertifika_bp.route("/yeni", methods=["GET", "POST"])
@yetki_gerekli("sertifika_yonet")
def yeni():
    if request.method == "POST":
        personel_ad = request.form.get("personel_ad", "").strip()
        kullanici_id = request.form.get("kullanici_id") or None
        tipi = request.form.get("sertifika_tipi", "nitelikli")
        seri_no = request.form.get("seri_no", "").strip()
        veren_kurum = request.form.get("veren_kurum", "Kamu SM").strip()
        baslangic = request.form.get("baslangic_tarihi", "").strip() or None
        bitis = request.form.get("bitis_tarihi", "").strip()
        aciklama = request.form.get("aciklama", "").strip()

        if not (personel_ad and bitis):
            flash("Personel adı ve bitiş tarihi zorunludur.", "hata")
            return redirect(url_for("sertifika.yeni"))

        calistir(
            """INSERT INTO sertifika (kullanici_id, personel_ad, sertifika_tipi, seri_no,
                                      veren_kurum, baslangic_tarihi, bitis_tarihi, aciklama)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (kullanici_id, personel_ad, tipi, seri_no, veren_kurum, baslangic, bitis, aciklama),
        )
        log_kaydet(aktif_kullanici()["id"], "Sertifika Ekleme",
                   f"{personel_ad} için e-imza sertifikası eklendi.")
        flash("Sertifika kaydı eklendi.", "basari")
        return redirect(url_for("sertifika.liste"))

    kullanicilar = sorgula(
        "SELECT id, ad_soyad FROM kullanici WHERE aktif = 1 ORDER BY ad_soyad")
    return render_template("sertifika/yeni.html", kullanicilar=kullanicilar)

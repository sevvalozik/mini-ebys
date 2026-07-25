"""
Raporlama ve istatistik modülü.
Belge sayılarını tür, durum ve birim bazında özetler; basit bir grafik verisi üretir.
"""
from flask import Blueprint, render_template
from database import sorgula
from yetki import yetki_gerekli

rapor_bp = Blueprint("rapor", __name__, url_prefix="/rapor")


@rapor_bp.route("/")
@yetki_gerekli("rapor_goruntule")
def rapor():
    # Tür bazında dağılım
    tur_dagilim = sorgula(
        "SELECT tur, COUNT(*) AS adet FROM belge GROUP BY tur ORDER BY adet DESC")
    # Durum bazında dağılım
    durum_dagilim = sorgula(
        "SELECT durum, COUNT(*) AS adet FROM belge GROUP BY durum ORDER BY adet DESC")
    # Birim bazında dağılım
    birim_dagilim = sorgula(
        """SELECT COALESCE(b.ad, 'Belirtilmemiş') AS birim, COUNT(*) AS adet
           FROM belge be LEFT JOIN birim b ON be.birim_id = b.id
           GROUP BY be.birim_id ORDER BY adet DESC"""
    )
    # Aylık belge sayısı (yıl-ay)
    aylik = sorgula(
        """SELECT substr(olusturma_tarihi, 1, 7) AS ay, COUNT(*) AS adet
           FROM belge GROUP BY ay ORDER BY ay"""
    )

    toplam = sorgula("SELECT COUNT(*) c FROM belge", tek=True)["c"]
    # Grafik çubuğu için en yüksek değeri baz al
    en_yuksek = max([r["adet"] for r in birim_dagilim], default=1)

    return render_template("rapor/rapor.html", tur_dagilim=tur_dagilim,
                           durum_dagilim=durum_dagilim, birim_dagilim=birim_dagilim,
                           aylik=aylik, toplam=toplam, en_yuksek=en_yuksek)

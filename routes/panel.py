"""
Ana panel (dashboard) modülü.
Kullanıcının rolüne göre özet istatistikleri ve bekleyen işleri gösterir.
"""
from flask import Blueprint, render_template
from database import sorgula
from yetki import giris_gerekli, aktif_kullanici

panel_bp = Blueprint("panel", __name__)


@panel_bp.route("/panel")
@giris_gerekli
def panel():
    k = aktif_kullanici()

    # Genel istatistikler
    istatistik = {
        "toplam_belge": sorgula("SELECT COUNT(*) c FROM belge", tek=True)["c"],
        "onay_bekleyen": sorgula(
            "SELECT COUNT(*) c FROM belge WHERE durum = 'onayda'", tek=True)["c"],
        "onaylanan": sorgula(
            "SELECT COUNT(*) c FROM belge WHERE durum = 'onaylandi'", tek=True)["c"],
        "taslak": sorgula(
            "SELECT COUNT(*) c FROM belge WHERE durum = 'taslak'", tek=True)["c"],
        "acik_talep": sorgula(
            "SELECT COUNT(*) c FROM talep WHERE durum IN ('yeni','atandi')", tek=True)["c"],
        "yaklasan_sertifika": sorgula(
            """SELECT COUNT(*) c FROM sertifika
               WHERE julianday(bitis_tarihi) - julianday('now') BETWEEN 0 AND 30""",
            tek=True)["c"],
    }

    # Bana havale edilen (bekleyen) belgeler
    bana_gelenler = sorgula(
        """
        SELECT b.*, k.ad_soyad AS olusturan_ad
        FROM havale h
        JOIN belge b     ON h.belge_id = b.id
        JOIN kullanici k ON b.olusturan_id = k.id
        WHERE (h.alan_kullanici_id = ? OR h.alan_birim_id = ?)
          AND b.durum IN ('onayda', 'taslak')
        GROUP BY b.id
        ORDER BY h.tarih DESC
        LIMIT 10
        """,
        (k["id"], k["birim_id"]),
    )

    # Son eklenen belgeler
    son_belgeler = sorgula(
        """
        SELECT b.*, k.ad_soyad AS olusturan_ad
        FROM belge b
        JOIN kullanici k ON b.olusturan_id = k.id
        ORDER BY b.id DESC LIMIT 8
        """
    )

    return render_template(
        "panel.html",
        istatistik=istatistik,
        bana_gelenler=bana_gelenler,
        son_belgeler=son_belgeler,
    )

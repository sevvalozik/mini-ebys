"""
Uzaktan Destek Kayıt modülü.
Personele ve ilçe kaymakamlıklarına verilen uzaktan teknik destek kayıtlarını tutar.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from database import sorgula, calistir
from yetki import yetki_gerekli, aktif_kullanici
from yardimcilar import log_kaydet

destek_bp = Blueprint("destek", __name__, url_prefix="/destek")


@destek_bp.route("/")
@yetki_gerekli("destek_goruntule")
def liste():
    kayitlar = sorgula(
        """SELECT d.*, k.ad_soyad AS destek_veren_ad, t.baslik AS talep_baslik
           FROM uzaktan_destek d
           LEFT JOIN kullanici k ON d.destek_veren_id = k.id
           LEFT JOIN talep t     ON d.talep_id = t.id
           ORDER BY d.id DESC"""
    )
    toplam_sure = sum((k["sure_dk"] or 0) for k in kayitlar)
    return render_template("destek/liste.html", kayitlar=kayitlar,
                           toplam_sure=toplam_sure)


@destek_bp.route("/yeni", methods=["GET", "POST"])
@yetki_gerekli("destek_yonet")
def yeni():
    k = aktif_kullanici()
    if request.method == "POST":
        personel_ad = request.form.get("personel_ad", "").strip()
        lokasyon = request.form.get("lokasyon", "").strip()
        ip_adresi = request.form.get("ip_adresi", "").strip()
        konu = request.form.get("konu", "").strip()
        aciklama = request.form.get("aciklama", "").strip()
        talep_id = request.form.get("talep_id") or None
        sure_dk = request.form.get("sure_dk", "").strip()
        sure_dk = int(sure_dk) if sure_dk.isdigit() else None

        if not (personel_ad and konu):
            flash("Personel adı ve konu zorunludur.", "hata")
            return redirect(url_for("destek.yeni"))

        calistir(
            """INSERT INTO uzaktan_destek
                 (personel_ad, lokasyon, ip_adresi, konu, aciklama, talep_id, destek_veren_id, sure_dk)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (personel_ad, lokasyon, ip_adresi, konu, aciklama, talep_id, k["id"], sure_dk),
        )
        log_kaydet(k["id"], "Uzaktan Destek", f"{personel_ad} ({lokasyon}) için destek kaydı.")
        flash("Uzaktan destek kaydı eklendi.", "basari")
        return redirect(url_for("destek.liste"))

    # Bağlanabilecek açık/atanmış arıza kayıtları
    talepler = sorgula(
        """SELECT id, baslik FROM talep
           WHERE durum IN ('yeni','atandi') ORDER BY id DESC""")
    return render_template("destek/yeni.html", talepler=talepler)

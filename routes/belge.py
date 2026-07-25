"""
Belge (Evrak) Yönetim modülü.
İşlevler: listeleme + arama/filtreleme, oluşturma, detay görüntüleme,
havale (yönlendirme), onaya sunma, onaylama/reddetme, dosya ekleme.
"""
import os
from flask import (Blueprint, render_template, request, redirect, url_for,
                   flash, current_app, send_from_directory, abort)
from werkzeug.utils import secure_filename
from database import sorgula, calistir
from yetki import giris_gerekli, yetki_gerekli, yetkisi_var_mi, aktif_kullanici
from yardimcilar import log_kaydet, evrak_no_uret, dosya_izinli_mi

belge_bp = Blueprint("belge", __name__, url_prefix="/belge")


@belge_bp.route("/")
@yetki_gerekli("belge_goruntule")
def liste():
    """Belge listesi + arama/filtreleme (konu, tür, durum, birim)."""
    arama = request.args.get("arama", "").strip()
    tur = request.args.get("tur", "").strip()
    durum = request.args.get("durum", "").strip()

    sql = """
        SELECT b.*, k.ad_soyad AS olusturan_ad, bi.ad AS birim_adi
        FROM belge b
        JOIN kullanici k  ON b.olusturan_id = k.id
        LEFT JOIN birim bi ON b.birim_id = bi.id
        WHERE 1 = 1
    """
    parametreler = []
    if arama:
        sql += " AND (b.konu LIKE ? OR b.evrak_no LIKE ? OR b.icerik LIKE ?)"
        anahtar = f"%{arama}%"
        parametreler += [anahtar, anahtar, anahtar]
    if tur:
        sql += " AND b.tur = ?"
        parametreler.append(tur)
    if durum:
        sql += " AND b.durum = ?"
        parametreler.append(durum)
    sql += " ORDER BY b.id DESC"

    belgeler = sorgula(sql, parametreler)
    return render_template("belge/liste.html", belgeler=belgeler,
                           arama=arama, tur=tur, durum=durum)


@belge_bp.route("/yeni", methods=["GET", "POST"])
@yetki_gerekli("belge_olustur")
def yeni():
    """Yeni belge (evrak) kaydı oluşturur."""
    k = aktif_kullanici()
    if request.method == "POST":
        konu = request.form.get("konu", "").strip()
        icerik = request.form.get("icerik", "").strip()
        tur = request.form.get("tur", "ic")
        gizlilik = request.form.get("gizlilik", "normal")

        if not konu:
            flash("Belge konusu boş olamaz.", "hata")
            return render_template("belge/yeni.html")

        # Dosya eki (opsiyonel)
        dosya_yolu = None
        dosya = request.files.get("dosya")
        if dosya and dosya.filename:
            if not dosya_izinli_mi(dosya.filename):
                flash("İzin verilmeyen dosya türü.", "hata")
                return render_template("belge/yeni.html")
            guvenli_ad = secure_filename(dosya.filename)
            kayit_adi = f"{evrak_no_uret().replace('-', '_')}_{guvenli_ad}"
            dosya.save(os.path.join(current_app.config["YUKLEME_DIZINI"], kayit_adi))
            dosya_yolu = kayit_adi

        evrak_no = evrak_no_uret()
        belge_id = calistir(
            """INSERT INTO belge (evrak_no, konu, icerik, tur, gizlilik,
                                  olusturan_id, birim_id, dosya_yolu, durum)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'taslak')""",
            (evrak_no, konu, icerik, tur, gizlilik, k["id"], k["birim_id"], dosya_yolu),
        )
        log_kaydet(k["id"], "Belge Oluşturma", f"{evrak_no} numaralı belge oluşturuldu.")
        flash(f"Belge oluşturuldu. Evrak No: {evrak_no}", "basari")
        return redirect(url_for("belge.detay", belge_id=belge_id))

    return render_template("belge/yeni.html")


@belge_bp.route("/<int:belge_id>")
@yetki_gerekli("belge_goruntule")
def detay(belge_id):
    """Belge detayı: bilgiler, havale geçmişi, onay geçmişi, birim/kullanıcı listesi."""
    belge = sorgula(
        """SELECT b.*, k.ad_soyad AS olusturan_ad, bi.ad AS birim_adi
           FROM belge b
           JOIN kullanici k  ON b.olusturan_id = k.id
           LEFT JOIN birim bi ON b.birim_id = bi.id
           WHERE b.id = ?""",
        (belge_id,), tek=True,
    )
    if belge is None:
        abort(404)

    havaleler = sorgula(
        """SELECT h.*, g.ad_soyad AS gonderen_ad, ak.ad_soyad AS alan_kullanici_ad,
                  ab.ad AS alan_birim_ad
           FROM havale h
           JOIN kullanici g       ON h.gonderen_id = g.id
           LEFT JOIN kullanici ak ON h.alan_kullanici_id = ak.id
           LEFT JOIN birim ab     ON h.alan_birim_id = ab.id
           WHERE h.belge_id = ? ORDER BY h.id DESC""",
        (belge_id,),
    )
    onaylar = sorgula(
        """SELECT o.*, k.ad_soyad AS onaylayan_ad
           FROM onay o JOIN kullanici k ON o.onaylayan_id = k.id
           WHERE o.belge_id = ? ORDER BY o.id DESC""",
        (belge_id,),
    )
    birimler = sorgula("SELECT * FROM birim ORDER BY ad")
    kullanicilar = sorgula(
        "SELECT id, ad_soyad FROM kullanici WHERE aktif = 1 ORDER BY ad_soyad")

    return render_template("belge/detay.html", belge=belge, havaleler=havaleler,
                           onaylar=onaylar, birimler=birimler, kullanicilar=kullanicilar)


@belge_bp.route("/<int:belge_id>/havale", methods=["POST"])
@yetki_gerekli("belge_havale")
def havale(belge_id):
    """Belgeyi başka bir birime/kullanıcıya havale eder."""
    k = aktif_kullanici()
    belge = sorgula("SELECT * FROM belge WHERE id = ?", (belge_id,), tek=True)
    if belge is None:
        abort(404)

    alan_birim_id = request.form.get("alan_birim_id") or None
    alan_kullanici_id = request.form.get("alan_kullanici_id") or None
    aciklama = request.form.get("aciklama", "").strip()

    if not alan_birim_id and not alan_kullanici_id:
        flash("Havale için birim veya kullanıcı seçmelisiniz.", "hata")
        return redirect(url_for("belge.detay", belge_id=belge_id))

    calistir(
        """INSERT INTO havale (belge_id, gonderen_id, alan_birim_id,
                               alan_kullanici_id, aciklama)
           VALUES (?, ?, ?, ?, ?)""",
        (belge_id, k["id"], alan_birim_id, alan_kullanici_id, aciklama),
    )
    log_kaydet(k["id"], "Havale", f"{belge['evrak_no']} numaralı belge havale edildi.")
    flash("Belge başarıyla havale edildi.", "basari")
    return redirect(url_for("belge.detay", belge_id=belge_id))


@belge_bp.route("/<int:belge_id>/onaya-sun", methods=["POST"])
@yetki_gerekli("belge_olustur")
def onaya_sun(belge_id):
    """Taslak belgeyi onay sürecine sokar."""
    k = aktif_kullanici()
    belge = sorgula("SELECT * FROM belge WHERE id = ?", (belge_id,), tek=True)
    if belge is None:
        abort(404)
    calistir("UPDATE belge SET durum = 'onayda' WHERE id = ?", (belge_id,))
    log_kaydet(k["id"], "Onaya Sunma", f"{belge['evrak_no']} onaya sunuldu.")
    flash("Belge onaya sunuldu.", "basari")
    return redirect(url_for("belge.detay", belge_id=belge_id))


@belge_bp.route("/<int:belge_id>/onayla", methods=["POST"])
@yetki_gerekli("belge_onayla")
def onayla(belge_id):
    """Belgeyi onaylar veya reddeder (birim amiri yetkisi)."""
    k = aktif_kullanici()
    belge = sorgula("SELECT * FROM belge WHERE id = ?", (belge_id,), tek=True)
    if belge is None:
        abort(404)

    karar = request.form.get("karar")  # onaylandi / reddedildi
    aciklama = request.form.get("aciklama", "").strip()
    if karar not in ("onaylandi", "reddedildi"):
        abort(400)

    calistir("UPDATE belge SET durum = ? WHERE id = ?", (karar, belge_id))
    calistir(
        "INSERT INTO onay (belge_id, onaylayan_id, durum, aciklama) VALUES (?, ?, ?, ?)",
        (belge_id, k["id"], karar, aciklama),
    )
    etiket = "onaylandı" if karar == "onaylandi" else "reddedildi"
    log_kaydet(k["id"], "Onay İşlemi", f"{belge['evrak_no']} {etiket}.")
    flash(f"Belge {etiket}.", "basari")
    return redirect(url_for("belge.detay", belge_id=belge_id))


@belge_bp.route("/dosya/<ad>")
@yetki_gerekli("belge_goruntule")
def dosya(ad):
    """Belgeye ekli dosyayı indirir/görüntüler."""
    return send_from_directory(current_app.config["YUKLEME_DIZINI"], ad)

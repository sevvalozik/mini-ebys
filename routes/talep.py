"""
Talep / Arıza Takip modülü (ISAY benzeri).
Bilgi İşlem birimine düşen arıza ve taleplerin kaydı, atanması ve çözülmesi.
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from database import sorgula, calistir
from yetki import yetki_gerekli, aktif_kullanici
from yardimcilar import log_kaydet

talep_bp = Blueprint("talep", __name__, url_prefix="/talep")


@talep_bp.route("/")
@yetki_gerekli("talep_goruntule")
def liste():
    durum = request.args.get("durum", "").strip()
    kategori = request.args.get("kategori", "").strip()

    sql = """
        SELECT t.*, a.ad_soyad AS acan_ad, at.ad_soyad AS atanan_ad, b.ad AS birim_adi
        FROM talep t
        JOIN kullanici a       ON t.acan_id = a.id
        LEFT JOIN kullanici at ON t.atanan_id = at.id
        LEFT JOIN birim b      ON t.birim_id = b.id
        WHERE 1 = 1
    """
    p = []
    if durum:
        sql += " AND t.durum = ?"; p.append(durum)
    if kategori:
        sql += " AND t.kategori = ?"; p.append(kategori)
    sql += " ORDER BY CASE t.oncelik WHEN 'yuksek' THEN 0 WHEN 'orta' THEN 1 ELSE 2 END, t.id DESC"

    talepler = sorgula(sql, p)
    return render_template("talep/liste.html", talepler=talepler,
                           durum=durum, kategori=kategori)


@talep_bp.route("/yeni", methods=["GET", "POST"])
@yetki_gerekli("talep_olustur")
def yeni():
    k = aktif_kullanici()
    if request.method == "POST":
        baslik = request.form.get("baslik", "").strip()
        aciklama = request.form.get("aciklama", "").strip()
        kategori = request.form.get("kategori", "diger")
        oncelik = request.form.get("oncelik", "orta")
        if not baslik:
            flash("Talep başlığı boş olamaz.", "hata")
            return render_template("talep/yeni.html")
        tid = calistir(
            """INSERT INTO talep (baslik, aciklama, kategori, oncelik, acan_id, birim_id)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (baslik, aciklama, kategori, oncelik, k["id"], k["birim_id"]),
        )
        log_kaydet(k["id"], "Talep Oluşturma", f"'{baslik}' talebi açıldı.")
        flash("Talebiniz oluşturuldu ve Bilgi İşlem birimine iletildi.", "basari")
        return redirect(url_for("talep.detay", talep_id=tid))
    return render_template("talep/yeni.html")


@talep_bp.route("/<int:talep_id>")
@yetki_gerekli("talep_goruntule")
def detay(talep_id):
    talep = sorgula(
        """SELECT t.*, a.ad_soyad AS acan_ad, at.ad_soyad AS atanan_ad, b.ad AS birim_adi
           FROM talep t
           JOIN kullanici a       ON t.acan_id = a.id
           LEFT JOIN kullanici at ON t.atanan_id = at.id
           LEFT JOIN birim b      ON t.birim_id = b.id
           WHERE t.id = ?""",
        (talep_id,), tek=True,
    )
    if talep is None:
        abort(404)
    # Atanabilecek Bilgi İşlem personeli (talep_yonet yetkisi olanlar)
    personel = sorgula(
        """SELECT DISTINCT k.id, k.ad_soyad
           FROM kullanici k
           JOIN rol_yetki ry ON k.rol_id = ry.rol_id
           JOIN yetki y      ON ry.yetki_id = y.id
           WHERE y.kod = 'talep_yonet' AND k.aktif = 1
           ORDER BY k.ad_soyad"""
    )
    return render_template("talep/detay.html", talep=talep, personel=personel)


@talep_bp.route("/<int:talep_id>/ata", methods=["POST"])
@yetki_gerekli("talep_yonet")
def ata(talep_id):
    atanan_id = request.form.get("atanan_id") or None
    if not atanan_id:
        flash("Atanacak personel seçiniz.", "hata")
        return redirect(url_for("talep.detay", talep_id=talep_id))
    calistir("UPDATE talep SET atanan_id = ?, durum = 'atandi' WHERE id = ?",
             (atanan_id, talep_id))
    log_kaydet(aktif_kullanici()["id"], "Talep Atama", f"Talep #{talep_id} atandı.")
    flash("Talep personele atandı.", "basari")
    return redirect(url_for("talep.detay", talep_id=talep_id))


@talep_bp.route("/<int:talep_id>/coz", methods=["POST"])
@yetki_gerekli("talep_yonet")
def coz(talep_id):
    cozum_notu = request.form.get("cozum_notu", "").strip()
    durum = request.form.get("durum", "cozuldu")  # cozuldu / kapandi
    calistir(
        """UPDATE talep SET durum = ?, cozum_notu = ?,
                            cozum_tarihi = datetime('now','localtime')
           WHERE id = ?""",
        (durum, cozum_notu, talep_id),
    )
    log_kaydet(aktif_kullanici()["id"], "Talep Çözme", f"Talep #{talep_id} {durum}.")
    flash("Talep güncellendi.", "basari")
    return redirect(url_for("talep.detay", talep_id=talep_id))

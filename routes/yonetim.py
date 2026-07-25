"""
Yönetim modülü (yalnızca yetkili roller).
İşlevler:
    - Kullanıcı yönetimi (ekleme, rol/birim atama, aktif/pasif)
    - Rol ve YETKİ YÖNETİMİ (yetki verme ekranı - RBAC matrisi)
    - Birim yönetimi
    - İşlem geçmişi (log) görüntüleme
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from werkzeug.security import generate_password_hash
from database import sorgula, calistir
from yetki import yetki_gerekli, aktif_kullanici
from yardimcilar import log_kaydet

yonetim_bp = Blueprint("yonetim", __name__, url_prefix="/yonetim")


# ------------------------------------------------------------------
# KULLANICI YÖNETİMİ
# ------------------------------------------------------------------
@yonetim_bp.route("/kullanicilar")
@yetki_gerekli("kullanici_yonet")
def kullanicilar():
    kullanicilar = sorgula(
        """SELECT k.*, r.ad AS rol_adi, b.ad AS birim_adi
           FROM kullanici k
           LEFT JOIN rol r   ON k.rol_id = r.id
           LEFT JOIN birim b ON k.birim_id = b.id
           ORDER BY k.ad_soyad"""
    )
    roller = sorgula("SELECT * FROM rol ORDER BY ad")
    birimler = sorgula("SELECT * FROM birim ORDER BY ad")
    return render_template("yonetim/kullanicilar.html", kullanicilar=kullanicilar,
                           roller=roller, birimler=birimler)


@yonetim_bp.route("/kullanicilar/ekle", methods=["POST"])
@yetki_gerekli("kullanici_yonet")
def kullanici_ekle():
    ad_soyad = request.form.get("ad_soyad", "").strip()
    kullanici_adi = request.form.get("kullanici_adi", "").strip()
    parola = request.form.get("parola", "")
    rol_id = request.form.get("rol_id") or None
    birim_id = request.form.get("birim_id") or None

    if not (ad_soyad and kullanici_adi and parola):
        flash("Ad soyad, kullanıcı adı ve parola zorunludur.", "hata")
        return redirect(url_for("yonetim.kullanicilar"))

    mevcut = sorgula("SELECT id FROM kullanici WHERE kullanici_adi = ?",
                     (kullanici_adi,), tek=True)
    if mevcut:
        flash("Bu kullanıcı adı zaten kullanılıyor.", "hata")
        return redirect(url_for("yonetim.kullanicilar"))

    calistir(
        """INSERT INTO kullanici (kullanici_adi, ad_soyad, parola_hash, rol_id, birim_id)
           VALUES (?, ?, ?, ?, ?)""",
        (kullanici_adi, ad_soyad, generate_password_hash(parola), rol_id, birim_id),
    )
    log_kaydet(aktif_kullanici()["id"], "Kullanıcı Ekleme", f"{ad_soyad} eklendi.")
    flash("Kullanıcı eklendi.", "basari")
    return redirect(url_for("yonetim.kullanicilar"))


@yonetim_bp.route("/kullanicilar/<int:kid>/guncelle", methods=["POST"])
@yetki_gerekli("kullanici_yonet")
def kullanici_guncelle(kid):
    """Kullanıcının rol/birim atamasını ve aktiflik durumunu günceller."""
    rol_id = request.form.get("rol_id") or None
    birim_id = request.form.get("birim_id") or None
    aktif = 1 if request.form.get("aktif") == "1" else 0
    calistir("UPDATE kullanici SET rol_id = ?, birim_id = ?, aktif = ? WHERE id = ?",
             (rol_id, birim_id, aktif, kid))
    log_kaydet(aktif_kullanici()["id"], "Kullanıcı Güncelleme",
               f"Kullanıcı #{kid} güncellendi.")
    flash("Kullanıcı güncellendi.", "basari")
    return redirect(url_for("yonetim.kullanicilar"))


# ------------------------------------------------------------------
# ROL ve YETKİ YÖNETİMİ  (yetki verme ekranı)
# ------------------------------------------------------------------
@yonetim_bp.route("/roller")
@yetki_gerekli("rol_yonet")
def roller():
    roller = sorgula(
        """SELECT r.*,
                  (SELECT COUNT(*) FROM rol_yetki ry WHERE ry.rol_id = r.id) AS yetki_sayisi,
                  (SELECT COUNT(*) FROM kullanici k WHERE k.rol_id = r.id) AS kullanici_sayisi
           FROM rol r ORDER BY r.ad"""
    )
    return render_template("yonetim/roller.html", roller=roller)


@yonetim_bp.route("/roller/<int:rol_id>/yetkiler", methods=["GET", "POST"])
@yetki_gerekli("rol_yonet")
def rol_yetkileri(rol_id):
    """
    Bir role hangi yetkilerin verildiğini gösteren ve düzenleyen ekran.
    Kurumdaki EBYS'de gözlemlenen 'yetki verme' işleminin karşılığıdır.
    """
    rol = sorgula("SELECT * FROM rol WHERE id = ?", (rol_id,), tek=True)
    if rol is None:
        abort(404)

    if request.method == "POST":
        # Formda işaretlenen yetki id'leri
        secilen = set(request.form.getlist("yetkiler"))
        # Önce role ait tüm yetkileri temizle, sonra seçilenleri yeniden ekle
        calistir("DELETE FROM rol_yetki WHERE rol_id = ?", (rol_id,))
        for yid in secilen:
            calistir("INSERT INTO rol_yetki (rol_id, yetki_id) VALUES (?, ?)",
                     (rol_id, int(yid)))
        log_kaydet(aktif_kullanici()["id"], "Yetki Güncelleme",
                   f"{rol['ad']} rolünün yetkileri güncellendi ({len(secilen)} yetki).")
        flash(f"'{rol['ad']}' rolünün yetkileri güncellendi.", "basari")
        return redirect(url_for("yonetim.rol_yetkileri", rol_id=rol_id))

    # Tüm yetkiler (gruplara ayrılmış) ve role atanmış olanlar
    tum_yetkiler = sorgula("SELECT * FROM yetki ORDER BY grup, ad")
    atanmis = {r["yetki_id"] for r in
               sorgula("SELECT yetki_id FROM rol_yetki WHERE rol_id = ?", (rol_id,))}

    # Yetkileri grup başlıklarına göre düzenle
    gruplar = {}
    for y in tum_yetkiler:
        gruplar.setdefault(y["grup"] or "Diğer", []).append(y)

    return render_template("yonetim/rol_yetkileri.html", rol=rol,
                           gruplar=gruplar, atanmis=atanmis)


# ------------------------------------------------------------------
# BİRİM YÖNETİMİ
# ------------------------------------------------------------------
@yonetim_bp.route("/birimler", methods=["GET", "POST"])
@yetki_gerekli("birim_yonet")
def birimler():
    if request.method == "POST":
        ad = request.form.get("ad", "").strip()
        kod = request.form.get("kod", "").strip() or None
        ust_birim_id = request.form.get("ust_birim_id") or None
        if ad:
            calistir("INSERT INTO birim (ad, kod, ust_birim_id) VALUES (?, ?, ?)",
                     (ad, kod, ust_birim_id))
            log_kaydet(aktif_kullanici()["id"], "Birim Ekleme", f"{ad} birimi eklendi.")
            flash("Birim eklendi.", "basari")
        return redirect(url_for("yonetim.birimler"))

    birimler = sorgula(
        """SELECT b.*, u.ad AS ust_ad
           FROM birim b LEFT JOIN birim u ON b.ust_birim_id = u.id
           ORDER BY b.ad"""
    )
    return render_template("yonetim/birimler.html", birimler=birimler)


# ------------------------------------------------------------------
# İŞLEM GEÇMİŞİ (LOG)
# ------------------------------------------------------------------
@yonetim_bp.route("/loglar")
@yetki_gerekli("log_goruntule")
def loglar():
    loglar = sorgula(
        """SELECT l.*, k.ad_soyad
           FROM log l LEFT JOIN kullanici k ON l.kullanici_id = k.id
           ORDER BY l.id DESC LIMIT 200"""
    )
    return render_template("yonetim/loglar.html", loglar=loglar)

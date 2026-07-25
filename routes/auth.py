"""
Kimlik doğrulama modülü: giriş (login), çıkış (logout) ve oturum yönetimi.
"""
from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from database import sorgula
from yardimcilar import log_kaydet

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/giris", methods=["GET", "POST"])
def giris():
    # Zaten giriş yapılmışsa panele gönder
    if "kullanici_id" in session:
        return redirect(url_for("panel.panel"))

    if request.method == "POST":
        kullanici_adi = request.form.get("kullanici_adi", "").strip()
        parola = request.form.get("parola", "")

        kullanici = sorgula(
            "SELECT * FROM kullanici WHERE kullanici_adi = ?",
            (kullanici_adi,),
            tek=True,
        )

        # Kullanıcı adı ve parola doğrulaması
        if kullanici is None or not check_password_hash(kullanici["parola_hash"], parola):
            flash("Kullanıcı adı veya parola hatalı.", "hata")
            return render_template("auth/giris.html")

        if not kullanici["aktif"]:
            flash("Hesabınız pasif durumda. Lütfen yönetici ile görüşün.", "hata")
            return render_template("auth/giris.html")

        # Oturumu başlat
        session.clear()
        session["kullanici_id"] = kullanici["id"]
        log_kaydet(kullanici["id"], "Giriş", f"{kullanici['ad_soyad']} sisteme giriş yaptı.")
        flash(f"Hoş geldiniz, {kullanici['ad_soyad']}.", "basari")
        return redirect(url_for("panel.panel"))

    return render_template("auth/giris.html")


@auth_bp.route("/cikis")
def cikis():
    if "kullanici_id" in session:
        log_kaydet(session["kullanici_id"], "Çıkış", "Kullanıcı oturumu kapattı.")
    session.clear()
    flash("Oturumunuz kapatıldı.", "basari")
    return redirect(url_for("auth.giris"))

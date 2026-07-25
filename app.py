"""
Mini EBYS - Elektronik Belge Yönetim Sistemi (Prototip)
Örnek Kamu Kurumu - Bilgi İşlem Birimi / Staj Projesi

Ana uygulama dosyası (application factory).
Çalıştırmak için:  python app.py
İlk kurulumda örnek verileri yüklemek için:  python seed.py
"""
from flask import Flask, render_template, redirect, url_for
from config import Config
import database
from yetki import aktif_kullanici, kullanici_yetkileri
from yardimcilar import (DURUM_ETIKET, TUR_ETIKET, TALEP_DURUM,
                         TALEP_KATEGORI, TALEP_ONCELIK, SERTIFIKA_TIP)


def uygulama_olustur():
    app = Flask(__name__)
    app.config.from_object(Config)
    # API yanıtlarında Türkçe karakterlerin ham (escape'siz) yazılması için
    app.json.ensure_ascii = False

    # Veritabanı kancalarını kaydet
    database.uygulamaya_kaydet(app)

    # Blueprint (modül) kayıtları
    from routes.auth import auth_bp
    from routes.panel import panel_bp
    from routes.belge import belge_bp
    from routes.yonetim import yonetim_bp
    from routes.rapor import rapor_bp
    from routes.talep import talep_bp
    from routes.sertifika import sertifika_bp
    from routes.destek import destek_bp
    from routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(api_bp)
    app.register_blueprint(panel_bp)
    app.register_blueprint(belge_bp)
    app.register_blueprint(yonetim_bp)
    app.register_blueprint(rapor_bp)
    app.register_blueprint(talep_bp)
    app.register_blueprint(sertifika_bp)
    app.register_blueprint(destek_bp)

    # Tüm şablonlarda kullanılabilecek ortak değişkenler
    @app.context_processor
    def ortak_degiskenler():
        k = aktif_kullanici()
        yetkiler = kullanici_yetkileri(k["id"]) if k else set()
        return {
            "aktif_kullanici": k,
            "kullanici_yetkileri": yetkiler,
            "DURUM_ETIKET": DURUM_ETIKET,
            "TUR_ETIKET": TUR_ETIKET,
            "TALEP_DURUM": TALEP_DURUM,
            "TALEP_KATEGORI": TALEP_KATEGORI,
            "TALEP_ONCELIK": TALEP_ONCELIK,
            "SERTIFIKA_TIP": SERTIFIKA_TIP,
        }

    # Ana sayfa -> panele yönlendir
    @app.route("/")
    def anasayfa():
        if aktif_kullanici():
            return redirect(url_for("panel.panel"))
        return redirect(url_for("auth.giris"))

    # Hata sayfaları
    @app.errorhandler(403)
    def yetkisiz(e):
        return render_template("hata.html", kod=403,
                               mesaj="Bu işlem için yetkiniz bulunmuyor."), 403

    @app.errorhandler(404)
    def bulunamadi(e):
        return render_template("hata.html", kod=404,
                               mesaj="Aradığınız sayfa bulunamadı."), 404

    return app


app = uygulama_olustur()


if __name__ == "__main__":
    # macOS'ta 5000 portu AirPlay Receiver tarafından kullanıldığından 8000 tercih edildi.
    app.run(debug=True, port=8000)

"""
REST API modülü (/api/v1).

Web arayüzünden bağımsız olarak; kimlik doğrulama, belge ve talep
işlemlerinin programatik (makineden makineye) yapılabilmesini sağlar.
Örnek kullanım alanları: mobil uygulama, diğer kurum yazılımlarıyla
entegrasyon, otomatik test araçları.

Kimlik doğrulama: POST /api/v1/giris ile alınan süreli token,
sonraki isteklerde "Authorization: Bearer <token>" başlığıyla gönderilir.
Yetki denetimi, web arayüzüyle aynı RBAC çekirdeği (yetki.py) üzerinden yapılır.
"""
from functools import wraps
from flask import Blueprint, request, jsonify, current_app, g
from werkzeug.security import check_password_hash
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
from database import sorgula, calistir
from yetki import kullanici_yetkileri
from yardimcilar import (log_kaydet, evrak_no_uret,
                         TUR_ETIKET, TALEP_KATEGORI, TALEP_ONCELIK)

api_bp = Blueprint("api", __name__, url_prefix="/api/v1")

# Token geçerlilik süresi: 8 saat (bir mesai günü)
TOKEN_GECERLILIK_SN = 8 * 60 * 60


def _imzalayici():
    """Uygulamanın gizli anahtarıyla token üreten/çözen imzalayıcı."""
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="api-token")


def api_yetki_gerekli(yetki_kodu=None):
    """API uç noktalarını token ve (verilmişse) yetki koduna göre korur."""
    def dekorator(f):
        @wraps(f)
        def sarmalayici(*args, **kwargs):
            baslik = request.headers.get("Authorization", "")
            if not baslik.startswith("Bearer "):
                return jsonify(hata="Token gerekli. Authorization: Bearer <token> başlığı gönderin."), 401
            try:
                kullanici_id = _imzalayici().loads(
                    baslik.removeprefix("Bearer "), max_age=TOKEN_GECERLILIK_SN)
            except SignatureExpired:
                return jsonify(hata="Token süresi dolmuş. Yeniden giriş yapın."), 401
            except BadSignature:
                return jsonify(hata="Geçersiz token."), 401

            kullanici = sorgula(
                "SELECT * FROM kullanici WHERE id = ? AND aktif = 1",
                (kullanici_id,), tek=True)
            if kullanici is None:
                return jsonify(hata="Kullanıcı bulunamadı veya pasif."), 401
            if yetki_kodu and yetki_kodu not in kullanici_yetkileri(kullanici["id"]):
                return jsonify(hata=f"Bu işlem için '{yetki_kodu}' yetkisi gerekli."), 403

            g.api_kullanici = kullanici
            return f(*args, **kwargs)
        return sarmalayici
    return dekorator


# ------------------------------------------------------------------
# Kimlik doğrulama
# ------------------------------------------------------------------
@api_bp.route("/giris", methods=["POST"])
def giris():
    """Kullanıcı adı/parola doğrular, süreli erişim token'ı döndürür."""
    veri = request.get_json(silent=True) or {}
    kullanici_adi = (veri.get("kullanici_adi") or "").strip()
    parola = veri.get("parola") or ""
    if not kullanici_adi or not parola:
        return jsonify(hata="kullanici_adi ve parola alanları zorunludur."), 400

    kullanici = sorgula(
        """SELECT k.*, r.ad AS rol_adi FROM kullanici k
           LEFT JOIN rol r ON k.rol_id = r.id
           WHERE k.kullanici_adi = ?""",
        (kullanici_adi,), tek=True)

    if kullanici is None or not check_password_hash(kullanici["parola_hash"], parola):
        return jsonify(hata="Kullanıcı adı veya parola hatalı."), 401
    if not kullanici["aktif"]:
        return jsonify(hata="Hesap pasif durumda."), 403

    token = _imzalayici().dumps(kullanici["id"])
    log_kaydet(kullanici["id"], "API Girişi", f"{kullanici['ad_soyad']} API üzerinden token aldı.")
    return jsonify(
        token=token,
        gecerlilik_sn=TOKEN_GECERLILIK_SN,
        kullanici={"id": kullanici["id"], "ad_soyad": kullanici["ad_soyad"],
                   "rol": kullanici["rol_adi"]},
    )


# ------------------------------------------------------------------
# Belge uç noktaları
# ------------------------------------------------------------------
@api_bp.route("/belgeler", methods=["GET"])
@api_yetki_gerekli("belge_goruntule")
def belge_listesi():
    """Belgeleri listeler; durum/tur/arama sorgu parametreleriyle filtrelenebilir."""
    sql = """SELECT b.id, b.evrak_no, b.konu, b.tur, b.durum, b.olusturma_tarihi,
                    k.ad_soyad AS olusturan, bi.ad AS birim
             FROM belge b
             JOIN kullanici k  ON b.olusturan_id = k.id
             LEFT JOIN birim bi ON b.birim_id = bi.id
             WHERE 1 = 1"""
    p = []
    if request.args.get("durum"):
        sql += " AND b.durum = ?"; p.append(request.args["durum"])
    if request.args.get("tur"):
        sql += " AND b.tur = ?"; p.append(request.args["tur"])
    if request.args.get("arama"):
        sql += " AND (b.konu LIKE ? OR b.evrak_no LIKE ?)"
        p += [f"%{request.args['arama']}%"] * 2
    sql += " ORDER BY b.id DESC"
    return jsonify(toplam=len(satirlar := sorgula(sql, p)),
                   belgeler=[dict(s) for s in satirlar])


@api_bp.route("/belgeler", methods=["POST"])
@api_yetki_gerekli("belge_olustur")
def belge_olustur():
    """Yeni belge kaydı oluşturur; otomatik evrak numarası atanır."""
    veri = request.get_json(silent=True) or {}
    konu = (veri.get("konu") or "").strip()
    if not konu:
        return jsonify(hata="konu alanı zorunludur."), 400
    tur = veri.get("tur", "ic")
    if tur not in TUR_ETIKET:
        return jsonify(hata=f"Geçersiz tur. Geçerli değerler: {', '.join(TUR_ETIKET)}"), 400

    k = g.api_kullanici
    evrak_no = evrak_no_uret()
    belge_id = calistir(
        """INSERT INTO belge (evrak_no, konu, icerik, tur, gizlilik,
                              olusturan_id, birim_id, durum)
           VALUES (?, ?, ?, ?, ?, ?, ?, 'taslak')""",
        (evrak_no, konu, (veri.get("icerik") or "").strip(), tur,
         veri.get("gizlilik", "normal"), k["id"], k["birim_id"]),
    )
    log_kaydet(k["id"], "Belge Oluşturma", f"{evrak_no} numaralı belge API ile oluşturuldu.")
    return jsonify(id=belge_id, evrak_no=evrak_no, konu=konu, tur=tur,
                   durum="taslak", mesaj="Belge başarıyla oluşturuldu."), 201


# ------------------------------------------------------------------
# Talep / arıza uç noktaları
# ------------------------------------------------------------------
@api_bp.route("/talepler", methods=["GET"])
@api_yetki_gerekli("talep_goruntule")
def talep_listesi():
    """Talepleri öncelik sırasıyla listeler; durum/kategori ile filtrelenebilir."""
    sql = """SELECT t.id, t.baslik, t.kategori, t.oncelik, t.durum,
                    t.olusturma_tarihi, a.ad_soyad AS acan, at.ad_soyad AS atanan
             FROM talep t
             JOIN kullanici a       ON t.acan_id = a.id
             LEFT JOIN kullanici at ON t.atanan_id = at.id
             WHERE 1 = 1"""
    p = []
    if request.args.get("durum"):
        sql += " AND t.durum = ?"; p.append(request.args["durum"])
    if request.args.get("kategori"):
        sql += " AND t.kategori = ?"; p.append(request.args["kategori"])
    sql += " ORDER BY CASE t.oncelik WHEN 'yuksek' THEN 0 WHEN 'orta' THEN 1 ELSE 2 END, t.id DESC"
    return jsonify(toplam=len(satirlar := sorgula(sql, p)),
                   talepler=[dict(s) for s in satirlar])


@api_bp.route("/talepler", methods=["POST"])
@api_yetki_gerekli("talep_olustur")
def talep_olustur():
    """Bilgi İşlem birimine yeni talep/arıza kaydı açar."""
    veri = request.get_json(silent=True) or {}
    baslik = (veri.get("baslik") or "").strip()
    if not baslik:
        return jsonify(hata="baslik alanı zorunludur."), 400
    kategori = veri.get("kategori", "diger")
    if kategori not in TALEP_KATEGORI:
        return jsonify(hata=f"Geçersiz kategori. Geçerli değerler: {', '.join(TALEP_KATEGORI)}"), 400
    oncelik = veri.get("oncelik", "orta")
    if oncelik not in TALEP_ONCELIK:
        return jsonify(hata=f"Geçersiz oncelik. Geçerli değerler: {', '.join(TALEP_ONCELIK)}"), 400

    k = g.api_kullanici
    talep_id = calistir(
        """INSERT INTO talep (baslik, aciklama, kategori, oncelik, acan_id, birim_id)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (baslik, (veri.get("aciklama") or "").strip(), kategori, oncelik,
         k["id"], k["birim_id"]),
    )
    log_kaydet(k["id"], "Talep Oluşturma", f"'{baslik}' talebi API ile açıldı.")
    return jsonify(id=talep_id, baslik=baslik, kategori=kategori, oncelik=oncelik,
                   durum="yeni", mesaj="Talep oluşturuldu ve Bilgi İşlem birimine iletildi."), 201


# ------------------------------------------------------------------
# Sistem durumu (izleme araçları için özet)
# ------------------------------------------------------------------
@api_bp.route("/durum", methods=["GET"])
@api_yetki_gerekli()
def durum():
    """Sistemdeki kayıt sayılarının özetini döndürür (izleme/panolar için)."""
    say = lambda tablo, kosul="": sorgula(
        f"SELECT COUNT(*) AS n FROM {tablo} {kosul}", tek=True)["n"]
    return jsonify(
        belge={"toplam": say("belge"), "onay_bekleyen": say("belge", "WHERE durum = 'onayda'")},
        talep={"toplam": say("talep"),
               "acik": say("talep", "WHERE durum IN ('yeni', 'atandi')")},
        sertifika={"toplam": say("sertifika")},
        kullanici={"aktif": say("kullanici", "WHERE aktif = 1")},
    )

"""
Yetkilendirme (Authorization) modülü.

Bu modül, Mini EBYS prototipinin çekirdeğini oluşturur. Rol Tabanlı Erişim
Kontrolü (Role Based Access Control - RBAC) mantığı burada uygulanmıştır:
    - Her kullanıcı bir role sahiptir.
    - Her role, bir veya birden fazla yetki (izin) tanımlanır.
    - Sayfa ve işlemlere erişim, kullanıcının rolünün ilgili yetkiye
      sahip olup olmamasına göre denetlenir.

Kurumun EBYS'sinde gözlemlenen "yetki verme" mantığı bu yapı ile modellenmiştir.
"""
from functools import wraps
from flask import session, redirect, url_for, flash, abort, g
from database import sorgula


def aktif_kullanici():
    """Oturumdaki kullanıcının kaydını (rol ve birim adıyla) döndürür."""
    if "kullanici_id" not in session:
        return None
    # İstek boyunca tekrar tekrar sorgulamamak için g üzerinde önbelleğe al
    if "aktif_kullanici" not in g:
        g.aktif_kullanici = sorgula(
            """
            SELECT k.*, r.ad AS rol_adi, b.ad AS birim_adi
            FROM kullanici k
            LEFT JOIN rol r   ON k.rol_id = r.id
            LEFT JOIN birim b ON k.birim_id = b.id
            WHERE k.id = ? AND k.aktif = 1
            """,
            (session["kullanici_id"],),
            tek=True,
        )
    return g.aktif_kullanici


def kullanici_yetkileri(kullanici_id):
    """Verilen kullanıcının rolüne tanımlı tüm yetki kodlarını küme olarak döndürür."""
    satirlar = sorgula(
        """
        SELECT y.kod
        FROM kullanici k
        JOIN rol_yetki ry ON k.rol_id = ry.rol_id
        JOIN yetki y      ON ry.yetki_id = y.id
        WHERE k.id = ?
        """,
        (kullanici_id,),
    )
    return {satir["kod"] for satir in satirlar}


def yetkisi_var_mi(yetki_kodu):
    """Aktif kullanıcının belirtilen yetkiye sahip olup olmadığını kontrol eder."""
    k = aktif_kullanici()
    if k is None:
        return False
    return yetki_kodu in kullanici_yetkileri(k["id"])


# ------------------------------------------------------------------
# Dekoratörler (route koruma)
# ------------------------------------------------------------------
def giris_gerekli(f):
    """Sadece oturum açmış kullanıcıların erişebileceği sayfaları korur."""
    @wraps(f)
    def sarmalayici(*args, **kwargs):
        if aktif_kullanici() is None:
            flash("Bu sayfayı görüntülemek için giriş yapmalısınız.", "uyari")
            return redirect(url_for("auth.giris"))
        return f(*args, **kwargs)
    return sarmalayici


def yetki_gerekli(yetki_kodu):
    """Belirli bir yetki gerektiren işlemleri korur (örn: belge_onayla)."""
    def dekorator(f):
        @wraps(f)
        def sarmalayici(*args, **kwargs):
            if aktif_kullanici() is None:
                flash("Bu sayfayı görüntülemek için giriş yapmalısınız.", "uyari")
                return redirect(url_for("auth.giris"))
            if not yetkisi_var_mi(yetki_kodu):
                # Yetkisiz erişim -> 403
                abort(403)
            return f(*args, **kwargs)
        return sarmalayici
    return dekorator

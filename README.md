# Mini EBYS — Rol Tabanlı Belge ve Talep Yönetim Sistemi

Kamu kurumlarında kullanılan EBYS (Elektronik Belge Yönetim Sistemi), e-imza
takibi ve talep/arıza takip sistemlerinden esinlenerek geliştirdiğim bir
prototip. Bu tür sistemlerin temel işleyiş mantığını (rol tabanlı
yetkilendirme, belge akışı, onay süreci) uçtan uca çalışan bir uygulama
üzerinden öğrenmek amacıyla yazıldı.

## Özellikler (Modüller)

**Belge Yönetimi (Mini EBYS)**
1. **Kimlik Doğrulama** — kullanıcı girişi ve oturum yönetimi
2. **Yetkilendirme (RBAC)** — rol tabanlı erişim kontrolü, rol-yetki matrisi (yetki verme)
3. **Birim Yönetimi** — kurumsal birim hiyerarşisi
4. **Belge Yönetimi** — gelen/giden/iç evrak kaydı, otomatik evrak no
5. **Havale** — belgeyi birime/kişiye yönlendirme
6. **Onay Akışı** — taslak → onayda → onaylandı/reddedildi
7. **Arama & Filtreleme** — konu, tür, durum bazında
8. **İşlem Geçmişi (Log)** — denetim izi
9. **Raporlama** — tür/durum/birim bazında istatistik ve grafik

**Yardımcı Modüller**
10. **Talep / Arıza Takibi** — arıza/talep açma, kategori/öncelik, atama, çözme
11. **E-İmza / Sertifika Takibi** — personel e-imza geçerlilik takibi, süresi yaklaşan uyarısı
12. **Uzaktan Destek Kaydı** — verilen uzaktan destek kayıtlarının takibi
13. **Ağ İzleme** — tanımlı hedeflerin (web sitesi, sunucu, ağ geçidi) periyodik erişilebilirlik kontrolü

## Teknolojiler

- Python 3 + Flask (blueprint mimarisi)
- SQLite veritabanı
- HTML + CSS (Jinja2 şablonları)
- Werkzeug (parola hashleme, güvenli dosya yükleme)

## Kurulum ve Çalıştırma

```bash
pip install -r requirements.txt   # bağımlılıklar
python seed.py                    # veritabanını oluştur + örnek veri
python app.py                     # http://127.0.0.1:5000
```

Docker ile:
```bash
docker compose up -d --build      # http://localhost:5050
```

## Demo Hesaplar (parola: `1234`)

| Kullanıcı  | Rol               | Yetkiler                                  |
|------------|-------------------|-------------------------------------------|
| `admin`    | Sistem Yöneticisi | Tüm modüller + yönetim                     |
| `amir`     | Birim Amiri       | Belge oluşturma, havale, onaylama, rapor  |
| `memur`    | Memur             | Belge oluşturma, havale                    |
| `izleyici` | İzleyici          | Yalnızca görüntüleme                       |

## Proje Yapısı

```
mini-ebys/
├── app.py              # Uygulama fabrikası, blueprint kayıtları
├── config.py           # Yapılandırma
├── database.py         # SQLite bağlantı katmanı
├── yetki.py            # Yetkilendirme (RBAC) çekirdeği
├── yardimcilar.py      # Log, evrak no üretimi, yardımcılar
├── ag_izleme.py         # Ağ izleme modülü
├── schema.sql          # Veritabanı şeması
├── seed.py             # Örnek veri yükleyici
├── routes/             # Modüller (auth, panel, belge, yonetim, rapor, ...)
├── templates/          # Arayüz şablonları
└── static/css/         # Stil dosyası
```

## Not

Demo verileri ve hesapları tamamen kurgusaldır; gerçek kişi veya kurum verisi
içermez.

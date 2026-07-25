"""
Ağ ve Servis Sağlığı İzleme Aracı
Örnek Kamu Kurumu - Bilgi İşlem Şube Müdürlüğü / Staj Projesi (İkinci Çalışma)

Kurum merkez binası ve bağlı birimlerin sunucu/servis sağlık durumlarını
periyodik olarak izler. Hedeflere ICMP (ping) veya HTTP isteği gönderir,
gecikme sürelerini (latency) milisaniye cinsinden ölçer, sonuçları CSV
dosyasına kaydeder ve kesinti/toparlanma olaylarını log dosyasına yazar.

Kullanım:
    python ag_izleme.py               # tek tur kontrol
    python ag_izleme.py --dongu       # sürekli izleme (ayarlardaki aralıkla)
    python ag_izleme.py --ozet        # kayıtlı ölçümlerden özet istatistik

Hedefler ag_izleme_ayarlar.json dosyasından okunur; böylece izlenecek
adresler kod değiştirilmeden güncellenebilir. (Gerçek kurum içi IP
adresleri gizlilik gereği yapılandırma dosyasında maskelenmiştir.)
"""
import argparse
import csv
import json
import logging
import re
import statistics
import subprocess
import time
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

TEMEL_DIZIN = Path(__file__).resolve().parent
AYAR_DOSYASI = TEMEL_DIZIN / "ag_izleme_ayarlar.json"
CSV_DOSYASI = TEMEL_DIZIN / "ag_izleme_gecmis.csv"
LOG_DOSYASI = TEMEL_DIZIN / "ag_izleme.log"

# Kesinti/toparlanma olaylarının yazıldığı log yapılandırması
logging.basicConfig(
    filename=LOG_DOSYASI,
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def ayarlari_yukle():
    """İzlenecek hedefleri ve genel ayarları JSON dosyasından okur."""
    with open(AYAR_DOSYASI, encoding="utf-8") as f:
        return json.load(f)


def ping_kontrol(hedef, zaman_asimi):
    """Hedefe tek ICMP paketi gönderir; (durum, gecikme_ms) döndürür."""
    try:
        sonuc = subprocess.run(
            ["ping", "-c", "1", hedef],
            capture_output=True, text=True, timeout=zaman_asimi,
        )
        if sonuc.returncode == 0:
            # Çıktıdaki "time=12.345 ms" değerini ayıkla
            eslesme = re.search(r"time=([\d.]+)\s*ms", sonuc.stdout)
            if eslesme:
                return "ERISILEBILIR", float(eslesme.group(1))
        return "ERISILEMIYOR", None
    except subprocess.TimeoutExpired:
        return "ZAMAN_ASIMI", None


def http_kontrol(adres, zaman_asimi):
    """Hedefe HTTP GET isteği gönderir; (durum, gecikme_ms, http_kodu) döndürür."""
    istek = urllib.request.Request(adres, headers={"User-Agent": "AgIzleme/1.0"})
    baslangic = time.perf_counter()
    try:
        with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
            gecikme = (time.perf_counter() - baslangic) * 1000
            return "ERISILEBILIR", round(gecikme, 1), yanit.status
    except urllib.error.HTTPError as hata:
        # Sunucu yanıt verdi ama hata kodu döndü (4xx/5xx)
        gecikme = (time.perf_counter() - baslangic) * 1000
        return "HATALI_YANIT", round(gecikme, 1), hata.code
    except Exception:
        return "ERISILEMIYOR", None, None


def csv_kaydet(satir):
    """Ölçüm sonucunu CSV geçmiş dosyasına ekler (dosya yoksa başlık yazar)."""
    yeni_dosya = not CSV_DOSYASI.exists()
    with open(CSV_DOSYASI, "a", newline="", encoding="utf-8") as f:
        yazici = csv.writer(f)
        if yeni_dosya:
            yazici.writerow(["zaman", "hedef", "tur", "durum", "gecikme_ms", "http_kodu"])
        yazici.writerow(satir)


def tek_tur(ayarlar, onceki_durumlar):
    """Tüm hedefleri bir kez kontrol eder, sonuçları kaydeder ve ekrana basar."""
    zaman_asimi = ayarlar.get("zaman_asimi_sn", 5)
    print(f"\n{'HEDEF':<28}{'TÜR':<7}{'DURUM':<16}{'GECİKME':<12}{'HTTP'}")
    print("-" * 70)

    for hedef in ayarlar["hedefler"]:
        ad, tur = hedef["ad"], hedef["tur"]
        http_kodu = ""
        if tur == "ping":
            durum, gecikme = ping_kontrol(hedef["adres"], zaman_asimi)
        else:
            durum, gecikme, http_kodu = http_kontrol(hedef["adres"], zaman_asimi)

        zaman = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        csv_kaydet([zaman, ad, tur, durum, gecikme if gecikme is not None else "", http_kodu])

        # Durum değişimlerini (kesinti / toparlanma) log dosyasına işle
        onceki = onceki_durumlar.get(ad)
        if durum != "ERISILEBILIR" and onceki in (None, "ERISILEBILIR"):
            logging.warning("KESİNTİ: %s (%s) yanıt vermiyor [durum=%s]", ad, hedef["adres"], durum)
        elif durum == "ERISILEBILIR" and onceki not in (None, "ERISILEBILIR"):
            logging.info("TOPARLANDI: %s (%s) yeniden erişilebilir", ad, hedef["adres"])
        onceki_durumlar[ad] = durum

        gecikme_metin = f"{gecikme} ms" if gecikme is not None else "-"
        print(f"{ad:<28}{tur:<7}{durum:<16}{gecikme_metin:<12}{http_kodu}")


def ozet_yazdir():
    """CSV geçmişinden hedef bazında erişilebilirlik ve gecikme istatistiği üretir."""
    if not CSV_DOSYASI.exists():
        print("Henüz ölçüm kaydı yok.")
        return
    olcumler = {}
    with open(CSV_DOSYASI, encoding="utf-8") as f:
        for satir in csv.DictReader(f):
            kayit = olcumler.setdefault(satir["hedef"], {"toplam": 0, "basarili": 0, "gecikmeler": []})
            kayit["toplam"] += 1
            if satir["durum"] == "ERISILEBILIR":
                kayit["basarili"] += 1
                if satir["gecikme_ms"]:
                    kayit["gecikmeler"].append(float(satir["gecikme_ms"]))

    print(f"\n{'HEDEF':<28}{'ÖLÇÜM':<8}{'ERİŞİM %':<10}{'MİN':<9}{'ORT':<9}{'MAKS'}")
    print("-" * 72)
    for ad, k in olcumler.items():
        oran = 100 * k["basarili"] / k["toplam"]
        if k["gecikmeler"]:
            en_az, ort, en_cok = (min(k["gecikmeler"]),
                                  statistics.mean(k["gecikmeler"]),
                                  max(k["gecikmeler"]))
            print(f"{ad:<28}{k['toplam']:<8}{oran:<10.1f}{en_az:<9.1f}{ort:<9.1f}{en_cok:.1f}")
        else:
            print(f"{ad:<28}{k['toplam']:<8}{oran:<10.1f}{'-':<9}{'-':<9}-")


def main():
    parser = argparse.ArgumentParser(description="Ağ ve servis sağlığı izleme aracı")
    parser.add_argument("--dongu", action="store_true", help="Sürekli izleme modu")
    parser.add_argument("--ozet", action="store_true", help="Kayıtlardan özet istatistik")
    argumanlar = parser.parse_args()

    if argumanlar.ozet:
        ozet_yazdir()
        return

    ayarlar = ayarlari_yukle()
    onceki_durumlar = {}
    logging.info("İzleme başlatıldı (%d hedef)", len(ayarlar["hedefler"]))

    if argumanlar.dongu:
        aralik = ayarlar.get("kontrol_araligi_sn", 60)
        try:
            while True:
                tek_tur(ayarlar, onceki_durumlar)
                time.sleep(aralik)
        except KeyboardInterrupt:
            logging.info("İzleme kullanıcı tarafından durduruldu")
            print("\nİzleme durduruldu.")
    else:
        tek_tur(ayarlar, onceki_durumlar)


if __name__ == "__main__":
    main()

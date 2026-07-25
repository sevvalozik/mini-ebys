# =====================================================================
# Kurum Bilgi İşlem Operasyon Otomasyonu - Docker imajı
# Çok aşamalı olmayan, tek aşamalı sade bir imaj tanımı.
# Derleme:   docker compose build
# Çalıştırma: docker compose up -d   ->  http://localhost:5050
# =====================================================================

# Temel imaj: küçük boyutlu resmi Python imajı
FROM python:3.12-slim

# Python'un .pyc üretmemesi ve logların anında akması için
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Uygulama dizini
WORKDIR /uygulama

# Önce yalnızca bağımlılık listesi kopyalanır; böylece kod değişse bile
# bu katman önbellekten kullanılır ve derleme hızlanır (katman önbellekleme)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn==23.0.0

# Uygulama kaynak kodu kopyalanır (.dockerignore ile gereksizler dışarıda tutulur)
COPY . .

# Konteyner içi kalıcı veri dizini (compose bu dizine volume bağlar)
ENV VERITABANI=/veri/ebys.db \
    YUKLEME_DIZINI=/veri/uploads

# Uygulamanın dinlediği port
EXPOSE 5000

# Başlangıç: veritabanı yoksa örnek verilerle oluştur, sonra
# üretim sınıfı WSGI sunucusu (gunicorn) ile uygulamayı başlat
CMD ["sh", "-c", "mkdir -p /veri && [ -f \"$VERITABANI\" ] || python seed.py; exec gunicorn --bind 0.0.0.0:5000 --workers 2 app:app"]

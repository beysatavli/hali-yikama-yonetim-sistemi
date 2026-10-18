# Akıllı Halı Yıkama Hizmet Platformu

YM 341 Yazılım Tasarımı ve Mimarisi dersi projesi.

## Backend'i çalıştırma

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # DATABASE_URL ve JWT_SECRET_KEY değerlerini doldurun
uvicorn app.main:app --reload
```

- Swagger arayüzü: <http://localhost:8000/docs>
- Sağlık kontrolü: `GET /api/health`

## Testler

```bash
cd backend
python -m pytest
```

## Hesaplar ve roller

- Müşteri kaydı: `POST /api/users/`
- Firma kaydı: `POST /api/users/vendor` (ardından `POST /api/vendors/` ile firma profili)
- Admin hesabı API'den açılamaz: `python -m app.scripts.create_admin --phone 5550000000`

## CORS

`localhost` / `127.0.0.1` üzerindeki tüm portlar geliştirme için izinlidir.
Canlı ortam adresleri `.env` içindeki `CORS_ORIGINS` ile verilir.

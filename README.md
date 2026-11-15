# Akıllı Halı Yıkama Hizmet Platformu

YM 341 Yazılım Tasarımı ve Mimarisi dersi projesi.

## Yerel demo 0.1

Repo kökünde `python3 scripts/demo.py start` ile ayrı demo veritabanı, backend,
Flutter müşteri ekranı ve React firma/kurye paneli birlikte açılır.
Müşteri: <http://127.0.0.1:8080> · Firma: <http://127.0.0.1:5173>.
Hesaplar, ön koşullar, gösterim akışı ve durdurma komutları: [Demo rehberi](docs/demo.md).
Müşteri uygulaması Selma'nın `85d844a` sürümünü esas alır; sipariş/randevu,
kayıt ve teklif ekranları bu sürümden gelir. Demo API adresi derlemede yapılandırılır.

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

Yerel API ayarları `backend/.env` dosyasından okunur. Şema, bu daldaki
`database/01_*.sql`–`database/40_*.sql` dosyalarıyla boş bir PostgreSQL veritabanına
kurulur. Bu ilk kurulum SQL dosyalarını mevcut/üretim veritabanında yeniden çalıştırmayın.

Güncel lojistik API'si için `gamze` dalındaki `37_transport_tasks.sql` dosyası da
gereklidir. `36_seed_carpet_types.sql` halı türleri kataloğunu mevcut kayıtları
değiştirmeden doldurur. Uygulama bu SQL dosyalarını açılışta otomatik çalıştırmaz.
Personel/araç entegrasyon testleri güncel `gamze/594c6bd` SQL 01–40 şemasını
kullanır. 38–40 dosyaları taşıma ekleme, geçmiş/durum ve başlatma korumalarını kurar.

## Testler

```bash
cd backend
python -m pytest
```

## Hesaplar ve roller

- Müşteri kaydı: `POST /api/users/`
- Firma kaydı: `POST /api/users/vendor` (ardından `POST /api/vendors/` ile firma profili)
- Admin hesabı API'den açılamaz: `python -m app.scripts.create_admin --phone 5550000000`

## Teklif akışı

- Firma taslak teklif oluşturur: `POST /api/quotes/`
- Taslağa kalem ekler: `POST /api/quotes/{quote_id}/items`
- Teklifi müşteriye gönderir: `PATCH /api/quotes/{quote_id}/send`
- Müşteri kesin teklifi kabul/reddeder: `POST /api/quotes/{quote_id}/decision`
- Sipariş tarafları teklifleri görür: `GET /api/quotes/order/{order_id}`
- Firma sahibi fiziksel kontrol oluşturur/listeleyebilir: `POST/GET /api/inspections/order-item/{order_item_id}`

Kesin teklif kalemleri sipariş kalemine ve fiziksel kontrol kaydına bağlanır. Müşteri
kabulünde toplam tutarı veritabanı hesaplar ve sipariş `awaiting_payment` durumuna geçer;
ret durumunda `price_rejected` olur. Fiziksel kontrolü firma sahibi veya yetkili personel
kaydetmelidir.

## Taşıma görevleri

Karşılıklı onaylanmış alım, teslimat ve geri teslimat randevularına personel/araç
ataması desteklenir. Firma sahibi, yöneticisi ve operasyon personeli görev atar;
kurye yalnızca kendisine atanmış görevleri görür ve ilerletir.

- Atanabilecek personel ve araçlar: `GET /api/transport-tasks/vendor/{vendor_id}/assignment-options`
- Atama: `POST /api/transport-tasks/`
- Firma görevleri: `GET /api/transport-tasks/vendor/{vendor_id}` (`offset`, `limit`)
- Görev detayı: `GET /api/transport-tasks/{task_id}`
- Durum: `PATCH /api/transport-tasks/{task_id}/status`

İstek örnekleri, veritabanı ön koşulları ve test komutları:
[Backend lojistik uyarlaması](docs/backend-logistics.md).

## Randevu ve saat aralıkları

- Müsaitlik: `GET /api/vendor-time-slots/vendor/{vendor_id}?slot_type=pickup`
- Firma saat aralığı oluşturma: `POST /api/vendor-time-slots/vendor/{vendor_id}`
- Kapasite/aktiflik: `PATCH /api/vendor-time-slots/{slot_id}`
- Müşteri veya firma talebi: `POST /api/appointments/`
- Sipariş geçmişi: `GET /api/appointments/order/{order_id}`
- Firma listesi: `GET /api/appointments/vendor/{vendor_id}`
- Detay: `GET /api/appointments/{appointment_id}`
- Onay/ret/iptal: `PATCH /api/appointments/{appointment_id}/status`
- Alternatif saat: `POST /api/appointments/{appointment_id}/reschedule`

Talebi yalnızca karşı taraf onaylar/reddeder. Alternatif saat, eski randevu ve
başlamamış taşıma görevinin iptaliyle yeni talebi tek transaction içinde oluşturur.
Başlamış/tamamlanmış taşımanın randevusu taşınamaz. Mevcut sipariş/ödeme durumları
bu API tarafından değiştirilmez.

Yetki tablosu ve JSON örnekleri: [Randevu API rehberi](docs/appointments.md).
## Firma personeli ve araçlar

- Personel ekleme/listeleme: `POST/GET /api/vendor-staff/vendor/{vendor_id}`
- Kendi firma üyelikleri: `GET /api/vendor-staff/me`
- Personel detayı/durumu: `GET /api/vendor-staff/{staff_id}`, `PATCH /api/vendor-staff/{staff_id}/status`
- Görev atama: `POST /api/vendor-staff/{staff_id}/roles`
- Görev kaldırma: `PATCH /api/vendor-staff/{staff_id}/roles/{role_id}/revoke`
- Araç ekleme/listeleme: `POST/GET /api/vehicles/vendor/{vendor_id}`
- Araç detayı/güncelleme/arşivleme: `GET/PATCH/DELETE /api/vehicles/{vehicle_id}`

Firma görevleri genel kullanıcı rol kayıtlarından ayrı tutulur; aktif görevler
giriş token'ına ve `/api/users/me` yanıtına yansır. Yeni görev sonrası yeniden
giriş gerekir. Açık taşıma varken kaynakları bozacak değişiklikler reddedilir.

Yetkiler ve JSON örnekleri: [Personel/araç API rehberi](docs/vendor-resources.md).

## CORS

`localhost` / `127.0.0.1` üzerindeki tüm portlar geliştirme için izinlidir.
Canlı ortam adresleri `.env` içindeki `CORS_ORIGINS` ile verilir.

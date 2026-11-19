# Akıllı Halı Yıkama Hizmet Platformu

YM 341 Yazılım Tasarımı ve Mimarisi dersi projesi.

## Yerel demo 0.1

Repo kökünde `python3 scripts/demo.py start` ile ayrı demo veritabanı, backend,
Flutter müşteri ekranı ve React firma/kurye ve admin panelleri birlikte açılır.
Müşteri <http://127.0.0.1:8080> · Firma <http://127.0.0.1:5173> · Admin <http://127.0.0.1:5174>.
Kurulum ve gösterim akışı [demo rehberinde](docs/demo.md).
Müşteri uygulaması Selma'nın `8eed536` sürümünden ön fiyat ve halı düzenleme
akışını içerir. Melike'nin `e96b55d` sürümünden admin başvuru yönetimi ve
firma profili düzenleme ortak API'ye bağlandı.
Demo API adresi derlemede yapılandırılır.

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
`database/01_*.sql`–`database/44_*.sql` dosyalarıyla boş bir PostgreSQL veritabanına
kurulur. Bu ilk kurulum SQL dosyalarını mevcut/üretim veritabanında yeniden çalıştırmayın.

Güncel lojistik API'si `gamze/60839d3` SQL 01–44 sözleşmesini kullanır.
`36_seed_carpet_types.sql` halı türleri kataloğunu mevcut kayıtları değiştirmeden
doldurur; 37 taşıma tablosunu, 38–42 görev/randevu korumalarını, 43 durum
geçmişini, 44 Türkçe geçmiş görünümünü kurar. Uygulama bu SQL dosyalarını
açılışta otomatik çalıştırmaz. Mevcut veritabanında yalnızca eksik adımlar,
yedek ve şema kontrolünden sonra sırasıyla uygulanmalıdır.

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

Ödeme durumu, sipariş sahibine `GET /api/orders/{order_id}/payment` ile sunulur.
Tahsilat için sağlayıcı adaptörü ve test hesabı gerekir. [Ödeme altyapısı](docs/payments.md).

## Sipariş ön fiyatı

`POST /api/orders/preview` mevcut tarife, seçilen ek hizmet ve alım/teslim
ücretleriyle kayıt oluşturmadan ön fiyat hesaplar. `POST /api/orders/with-estimate`
siparişi ve gönderilmiş ön fiyatı birlikte kaydeder; önizleme değişirse yeni
onay ister. Asgari tutar farkı ve koşullu geri teslim ücreti otomatik eklenmez.

İstekler, ücret kuralları ve SQL eşleştirmeleri
[Ön fiyat rehberinde](docs/order-estimates.md).

## Firma keşfi ve hizmet bölgeleri

`GET /api/vendors/search` il/ilçe, halı türü/m² tarifesi, asgari sipariş tutarı,
hizmet süresi ve müsait alım saatiyle arama/sıralama sağlar. Firma sahibi/yöneticisi
mevcut SQL hizmet bölgelerini ve alım/teslim/geri teslim ücretlerini yönetebilir.
İl/ilçe uçları veritabanındaki kataloğu sunar; tam coğrafi veri ayrıca doldurulmalıdır.

SQL eşleştirmeleri, yetkiler ve istek örnekleri
[Firma keşfi rehberinde](docs/vendor-discovery.md).

## Halı QR ve hizmet geçmişi

`/api/order-items` uçları sipariş halısının `tracking_code` alanıyla yetkili QR
üretme ve takip okuması sağlar. `/api/carpets/{id}/passport` müşterinin kendi
halısına ait geçmiş sipariş, kontrol, teklif, fotoğraf ve taşıma kayıtlarını
birlikte döndürür. Halı arşivleme `PATCH /api/carpets/{id}/active` ile yapılır.

Kullanım, yetkiler ve Gamze'nin SQL alanlarıyla eşleştirmeler
[Halı takip rehberinde](docs/carpet-tracking.md).

## Fotoğraf ve kontrol kanıtları

`/api/evidence` altında fotoğraf yükleme/yetkili indirme, halının leke ve hasar
kayıtları, gözlem–fotoğraf bağlantıları ve kesin teklifin kontrol sürümüne ait
kanıtları okuma uçları bulunur. Müşteri beyanı alımdan önce, tesis kanıtı fiziksel
kontrol aşamasında kaydedilir. Fotoğraflar özel yerel depoda tutulur.

Kurulum, multipart istekleri, rol/aşama tablosu ve sürüm koruması
[Fotoğraf ve kontrol kanıtı rehberinde](docs/photo-evidence.md).

## Taşıma görevleri

Karşılıklı onaylanmış alım, teslimat ve geri teslimat randevularına personel/araç
ataması desteklenir. Firma sahibi, yöneticisi ve operasyon personeli görev atar;
kurye yalnızca kendisine atanmış görevleri görür ve ilerletir.

- Atanabilecek personel ve araçlar: `GET /api/transport-tasks/vendor/{vendor_id}/assignment-options`
- Atama: `POST /api/transport-tasks/`
- Firma görevleri: `GET /api/transport-tasks/vendor/{vendor_id}` (`offset`, `limit`)
- Görev detayı: `GET /api/transport-tasks/{task_id}`
- Randevu adresi ve görev bağlamı: `GET /api/transport-tasks/{task_id}/context`
- Durum: `PATCH /api/transport-tasks/{task_id}/status`
- Durum geçmişi: `GET /api/transport-tasks/{task_id}/history` (`offset`, `limit`)
- Fiziksel alım: `POST /api/transport-tasks/{task_id}/complete-pickup`

Görev tamamlandığında bağlı randevu da aynı transaction'da tamamlanır.
Geçmişi SQL 43 tetikleyicisi kaydeder; API yalnızca yetkili firma personeline
ve atanmış aktif kuryeye okuma erişimi verir. Fiziksel alım ucu görev ve
randevuyu tamamlarken siparişi aynı transaction'da `picked_up` yapar.
Atanmış kurye normal teslimatı başlattığında sipariş `out_for_delivery`,
geri teslimi başlattığında `returning` olur. Görev ve randevu tamamlandığında
sipariş kalıcı müşteri teslim onayını bekler.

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
Başlamış/tamamlanmış taşımanın randevusu taşınamaz. Geri teslim randevusu
onaylandığında sipariş `return_scheduled` olur. Başlamadan iptal edilir veya
başka saat önerilirse sipariş tekrar `price_rejected` olur.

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

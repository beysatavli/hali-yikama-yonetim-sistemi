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

Yerel API ayarları `backend/.env` dosyasından okunur. Şema, `gamze` dalındaki
`database/01_*.sql`–`database/35_*.sql` dosyalarıyla boş bir PostgreSQL veritabanına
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

## Taşıma görevleri

Karşılıklı onaylanmış alım, teslimat ve geri teslimat randevularına personel/araç
ataması desteklenir. Firma sahibi, yöneticisi ve operasyon personeli görev atar;
kurye yalnızca kendisine atanmış görevleri görür ve ilerletir.

- Atanabilecek personel ve araçlar: `GET /api/transport-tasks/vendor/{vendor_id}/assignment-options`
- Atama: `POST /api/transport-tasks/`
- Firma görevleri: `GET /api/transport-tasks/vendor/{vendor_id}` (`offset`, `limit`)
- Görev detayı: `GET /api/transport-tasks/{task_id}`
- Durum: `PATCH /api/transport-tasks/{task_id}/status`
- Durum geçmişi: `GET /api/transport-tasks/{task_id}/history` (`offset`, `limit`)

Görev tamamlandığında bağlı randevu da aynı transaction'da tamamlanır.
Geçmişi SQL 43 tetikleyicisi kaydeder; API yalnızca yetkili firma personeline
ve atanmış aktif kuryeye okuma erişimi verir. Sipariş/ödeme durumu bu işlemle değişmez.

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

## Veritabanı Mimarisi ve Bireysel Katkı Takibi

Uygulamanın veritabanı PostgreSQL üzerinde tasarlanmış ve pgAdmin 4 ile yönetilmiştir. `database/` klasöründeki numaralı SQL dosyaları; kullanıcı ve yetki yönetiminden siparişin alınması, tesiste kontrolü, yıkanması ve teslim edilmesine kadar platformun ana iş akışlarını destekler. Tablolar ilişkiler, birincil/yabancı anahtarlar ve doğrulama kısıtlarıyla bağlanır; durum geçmişi, zaman damgaları ve iş kuralları gereken yerlerde görünüm, fonksiyon ve tetikleyiciler kullanılır.

### Gamze'nin bireysel çalışmaları

Veritabanı çalışmalarında aşağıdaki uygulama ve kontrol sorumluluklarını bireysel olarak yürüttüm:

- Proje dokümanındaki müşteri, halı yıkama firması ve platform yöneticisi ihtiyaçlarını veritabanı gereksinimlerine dönüştürdüm; tabloların hangi iş akışlarını desteklemesi gerektiğini takip ettim.
- PostgreSQL veritabanında numaralı SQL kurulumlarını pgAdmin 4 üzerinden aşamalı olarak uyguladım. Oluşan tabloları, görünümleri ve tetikleyicileri sorgularla kontrol ederek kurulumun hangi aşamada olduğunu izledim.
- Kullanıcı/rol, firma ve hizmet bölgeleri, halı türü ve leke katalogları, ek hizmet ve fiyatlandırma, halı ve sipariş kayıtları gibi temel veri gruplarının kurulumu ve proje kapsamına uyumlandırılması üzerinde çalıştım.
- Randevu, fiziksel halı kontrolü, teklif/revizyon ve müşteri onayı; ödeme, iade, teslimat, taşıma görevleri ve kalite kontrol süreçlerinin veritabanında izlenmesine yönelik kurulumları yürüttüm.
- Sipariş, ödeme, iade ve taşıma durum geçmişleri ile gerekli görünüm, doğrulama kısıtı ve tetikleyici yapılarını pgAdmin'de uygulayıp sonuçlarını kontrol ettim.
- Platform ayarlarının saklanması için `database/72_system_parameters.sql` dosyasını hazırladım.
- Bildirim gönderim ve teslimat kayıtları için `database/73_notification_deliveries.sql` dosyasını hazırladım; kayıtların durum geçişleri ve korunmasına yönelik tetikleyici kurallarını uyguladım.
- Firma değerlendirme modülü için `database/74_review_management.sql` dosyasını hazırladım. Bu modül puan, yorum fotoğrafı, firma yanıtı ve moderasyon geçmişi kayıtlarını kapsar.
- Tekrar yıkama ve bakım takibi için `database/75_carpet_maintenance_reminders.sql` dosyasını hazırladım ve güncelleme zamanını yöneten tetikleyiciyi kurdum.
- `database/51_vendor_payouts.sql` dosyasında temiz kurulum sırasında fark edilen sözdizimi hatasını düzelttim ve değişikliği `gamze` branch'ine gönderdim.
- SQL betiklerini çalıştırırken karşılaştığım transaction ve mevcut nesne hatalarını inceleyip veritabanı durumunu kontrol ederek kuruluma devam ettim.
- Çalışma dosyalarını `gamze` branch'indeki `database/` klasörüne ekledim; kendi hazırladığım modüllerin pgAdmin kurulum çıktılarını doğruladım.

### Ekip çalışması kapsamında yaptığım katkılar

- Veritabanı çalışmalarını ekipçe incelemeye açmak ve `develop` dalına entegrasyonunu takip etmek için `gamze → develop` yönünde taslak [PR #19](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/19) oluşturdum; inceleme bekleyen alanları PR açıklamasında belirttim.
- [PR #1 backend incelemesinde](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/1) halı-kullanıcı yabancı anahtarının modelde tanımlanması, kullanıcı `created_at` alanına veritabanı varsayılanı eklenmesi ve sipariş kayıtlarında transaction bütünlüğünün korunması için somut öneriler paylaştım. Ekip arkadaşım bu önerileri uyguladığını PR'da bildirdi.
- PR #19 üzerinden backend ile SQL eşleşmesinin incelenmesini istedim; özellikle teklif, teklif kalemleri, teklif kararları ve randevu tablolarının ilişkilerini ve kapasite kontrollerini incelemeye açtım.
- Ekip arkadaşlarımdan firma ve yönetici panellerinin ilerleme durumunu ve veritabanı tarafında ihtiyaç duydukları desteği öğrenmek için iletişim kurdum; işleri entegrasyon sırasına göre planlamaya çalıştım.
- `database/36_seed_carpet_types.sql` başlangıç verisi dosyasını hazırladım. Yün, Shaggy, El Dokuması, Makine Dokuması, İpek, Kilim ve Diğer/Bilinmiyor halı türlerini tekrar çalıştırmada çoğaltma yapmayacak şekilde ekledim.
- Lojistik backend değişikliklerinin incelemesinde personel kimliği eşleşmesi, firma/kurye yetkileri, onaylı randevu şartı, alım ve teslimat aşamaları, eşzamanlı görev atama ve saat çakışması kontrolleri için değerlendirme başlıkları ilettim.
- SQL şeması ile uygulama/backend arasındaki uyumu, ekip arkadaşlarının incelemeleri ve pgAdmin kurulum sonuçları üzerinden birlikte kontrol ettim; bulunan eksik veya hatalı adımların tamamlanmasına katkı sağladım.

Bu bölüm, bireysel olarak yürüttüğüm veritabanı uygulama ve modül çalışmalarını ekip arkadaşlarının backend geliştirmelerine yaptığım kod incelemesi, gereksinim iletişimi ve entegrasyon katkılarından ayrı gösterir.

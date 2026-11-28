# Akıllı Halı Yıkama Hizmet Platformu

Halı yıkama hizmetini sipariş anından teslimata kadar tek bir sistemde yöneten platform.
Müşteri mobil uygulamadan firma bulur, sipariş ve randevu oluşturur, fiyat teklifini
onaylar ve halılarını takip eder. Firma, kurye ve yönetici işlemleri web panellerinden
yürütülür.

**YM 341 Yazılım Tasarımı ve Mimarisi** dersi projesi.

## İçindekiler

- [Mimari](#mimari)
- [Özellikler](#özellikler)
- [Sipariş akışı](#sipariş-akışı)
- [Hızlı başlangıç: yerel demo](#hızlı-başlangıç-yerel-demo)
- [Elle kurulum](#elle-kurulum)
- [Testler](#testler)
- [Proje yapısı](#proje-yapısı)
- [Bilinen sınırlar](#bilinen-sınırlar)
- [Ekip](#ekip)

## Mimari

```mermaid
flowchart LR
    M["Müşteri uygulaması<br/>(Flutter)"] --> A
    F["Firma ve kurye paneli<br/>(React)"] --> A
    Y["Yönetici paneli<br/>(React)"] --> A
    A["REST API<br/>(FastAPI)"] --> D[("PostgreSQL")]
```

| Katman | Teknoloji |
| --- | --- |
| Mobil uygulama | Flutter, Dart (`http`, `shared_preferences`, `image_picker`, `qr_flutter`) |
| Web panelleri | React 19, TypeScript, Vite |
| Backend | Python, FastAPI, SQLAlchemy, JWT ile kimlik doğrulama |
| Veritabanı | PostgreSQL (tablolar, kısıtlar ve tetikleyiciler) |

Arayüzler veritabanına doğrudan erişmez; bütün işlemler REST API üzerinden yapılır.
Yetki kontrolleri API'de, veri bütünlüğü kuralları ayrıca veritabanında uygulanır.

## Özellikler

### Müşteri uygulaması

- Kayıt, giriş, kalıcı oturum, profil düzenleme ve şifre değiştirme
- Kayıtlı adresler ve ayrı teslimat adresi
- Firma listeleme, arama, filtreleme, öneriler, fiyat listesi ve yorumlar
- Dijital halı kartları: ekleme, düzenleme, arşivleme ve yıkama geçmişi
- Halı fotoğrafı, leke ve hasar bildirimi; fotoğraf analizi izni ve sonuçları
- Ön fiyat ve ek hizmet seçimiyle sipariş oluşturma, hizmet koşullarının onayı
- Alım, teslimat ve geri teslimat randevuları (onay, ret, yeni saat önerisi, iptal)
- Kesin fiyat teklifini kontrol kanıtlarıyla inceleme, onaylama veya reddetme
- Sipariş geçmişi, bildirimler, teslimat QR kodu ve teslim onayı
- Sipariş iptali, firma değerlendirmesi ve şikâyet

### Firma ve kurye paneli

- Randevu onayı, saat aralığı ve kapasite yönetimi
- Personel, rol ve araç yönetimi; kurye görevi atama
- Tesise kabul, halı bazında fiziksel kontrol ve kesin teklif hazırlama
- Yıkama, kurutma, kalite kontrol ve paketleme adımları
- QR koduyla teslimat ve geri teslimat
- Finans kayıtları ve dönem raporları

### Yönetici paneli

- Firma başvurularını onaylama ve reddetme
- Kullanıcı, sipariş geçmişi ve rapor ekranları
- Şikâyet inceleme
- Kampanya ve bildirim şablonu yönetimi

## Sipariş akışı

1. Müşteri firmayı, halıları, adresi ve alım saatini seçer; ön fiyatı görür.
2. Firma randevuyu onaylar ve kurye görevi atar.
3. Kurye halıları alır, firma tesise kabul edip fiziksel kontrol yapar.
4. Firma kesin fiyat teklifini gönderir.
5. Müşterinin kararına göre:
   - **Onay:** ödeme → yıkama → kalite kontrol → paketleme → QR ile teslimat →
     müşteri onayı → `delivered`
   - **Ret:** geri teslimat → QR ile teslim kaydı → müşteri onayı → `returned`

> Ödeme adımı bu sürümde **simüle edilir**; gerçek para tahsil edilmez.

## Hızlı başlangıç: yerel demo

Tek komut ayrı bir PostgreSQL kümesi, API ve üç arayüzü birlikte kurar. Mevcut
veritabanınıza ve `.env` dosyalarınıza dokunmaz.

### Gereksinimler

macOS veya Linux. `PATH` içinde şunlar bulunmalıdır: Python, Node.js ve npm, Flutter,
PostgreSQL (`initdb`, `pg_ctl`).

Doğrulanan sürümler: Python 3.13 / 3.14, Node 24, Flutter 3.47.5 (Dart 3.13.4),
PostgreSQL 16. İlk çalıştırmada paket indirmek için internet gerekir.

### Çalıştırma

Depo kök klasöründe:

```bash
python3 scripts/demo.py start
```

| Ekran | Adres |
| --- | --- |
| Müşteri (Flutter web) | <http://127.0.0.1:8082> |
| Firma ve kurye | <http://127.0.0.1:5183> |
| Yönetici | <http://127.0.0.1:5184> |
| API dokümantasyonu (Swagger) | <http://127.0.0.1:8000/docs> |

Diğer komutlar:

```bash
python3 scripts/demo.py status
```

```bash
python3 scripts/demo.py stop
```

Arayüzleri yeniden derlemeye zorlamak için `start --rebuild` kullanın. `stop` veri
silmez; demo kayıtları `.demo/` klasöründe kalır.

### Demo hesapları

Bütün hesapların parolası `Demo12345!` (yalnızca yerel demo içindir).

| Rol | Telefon |
| --- | --- |
| Müşteri | 5552000001 |
| Firma sahibi | 5552000002 |
| Kurye | 5552000003 |
| Personel adayı | 5552000004 |
| Yönetici | 5552000099 |

Firma ve kurye hesaplarını ayrı sekmelerde açabilirsiniz.

### Uçtan uca senaryolar

Demo çalışırken, kurgusal siparişlerle:

```bash
.venv/bin/python scripts/demo_smoke.py --through-delivery
```

```bash
.venv/bin/python scripts/demo_smoke.py --through-return
```

```bash
.venv/bin/python scripts/demo_smoke.py --photo-analysis
```

Sırasıyla teslimatla biten akışı, teklif reddi ve geri teslimat akışını ve simüle
fotoğraf analizini çalıştırır.

## Elle kurulum

Komutlar depo kök klasöründen başlar.

### 1. Veritabanı

SQL dosyaları **boş** bir veritabanına, sırasıyla uygulanır: önce `database/01`–`71`,
ardından `backend/sql/` altındaki beş dosya.

```bash
createdb hali_yikama
```

```bash
for f in database/[0-9][0-9]_*.sql \
  backend/sql/order_customer_notifications.sql \
  backend/sql/campaign_quote_amount.sql \
  backend/sql/vendor_review_moderation.sql \
  backend/sql/notification_delivery.sql \
  backend/sql/customer_workflow_notifications.sql; do
  psql -d hali_yikama -v ON_ERROR_STOP=1 -q -f "$f" || break
done
```

> Kurulum dosyalarını verisi olan bir veritabanında yeniden çalıştırmayın.

### 2. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` dosyasında en az şu iki değeri doldurun (kullanıcı adını kendinize göre değiştirin):

```ini
DATABASE_URL=postgresql+psycopg://KULLANICI@localhost:5432/hali_yikama
JWT_SECRET_KEY=uzun-ve-gizli-bir-deger
```

```bash
uvicorn app.main:app --reload
```

- Swagger: <http://localhost:8000/docs>
- Sağlık kontrolü: <http://localhost:8000/api/health>

Yönetici hesabı API'den açılamaz; `backend` klasöründe şu komutla oluşturulur:

```bash
python -m app.scripts.create_admin --phone 5550000000
```

### 3. Web panelleri

Her panel ayrı bir terminalde:

```bash
cd firma-panel && npm ci && npm run dev
```

```bash
cd admin-panel && npm ci && npm run dev
```

API adresi varsayılan olarak `http://localhost:8000`'dir; `VITE_API_URL` ortam
değişkeniyle değiştirilebilir.

### 4. Mobil uygulama

Backend çalışırken, iOS simülatörü açıkken:

```bash
cd frontend && flutter pub get && flutter run
```

Uygulama `http://localhost:8000` adresine bağlanır. Android emülatörü veya gerçek
telefon için `frontend/lib/services/api_service.dart` içindeki `baseUrl` değerinin
bilgisayarın erişilebilir adresiyle değiştirilmesi gerekir.

## Testler

| Bölüm | Komut |
| --- | --- |
| Backend | `cd backend && python -m pytest` |
| Mobil uygulama | `cd frontend && flutter analyze && flutter test` |
| Firma paneli | `cd firma-panel && npm run lint && npm test && npm run build` |
| Yönetici paneli | `cd admin-panel && npm run lint && npm test && npm run build` |

PostgreSQL'e özgü backend testleri, `TEST_POSTGRES_ADMIN_URL` ortam değişkeni
verildiğinde geçici test veritabanlarında çalışır; verilmezse atlanır.

## Proje yapısı

```text
├── admin-panel/     Yönetici paneli (React)
├── backend/         REST API (FastAPI), ek SQL dosyaları ve testler
├── database/        PostgreSQL şeması (sıralı SQL dosyaları)
├── docs/            API rehberleri, demo rehberi ve diyagramlar
├── firma-panel/     Firma ve kurye paneli (React)
├── frontend/        Müşteri mobil uygulaması (Flutter)
└── scripts/         Yerel demo başlatıcısı ve uçtan uca senaryolar
```

Mobil uygulamanın içi:

```text
frontend/lib/
├── models/      Backend'den gelen verilerin sınıfları
├── screens/     Uygulama ekranları
├── services/    Bütün HTTP istekleri (api_service.dart)
├── widgets/     Tekrar kullanılan arayüz parçaları
└── theme.dart   Renkler ve genel stil
```

Ayrıntılı belgeler:

- [Backend ve API rehberi](backend/README.md)
- [Demo rehberi](docs/demo.md)
- [Randevu API'si](docs/appointments.md)
- [Lojistik ve taşıma görevleri](docs/backend-logistics.md)
- [Personel ve araç yönetimi](docs/vendor-resources.md)

## Bilinen sınırlar

- **Ödeme** gerçek bir ödeme sağlayıcısına bağlı değildir.
- **Fotoğraf analizi** demo ortamında simüle sonuç üretir. Gerçek analiz için harici bir
  servis ve anahtar yapılandırılmalıdır. Nihai değerlendirme her zaman fiziksel
  kontrole dayanır.
- **E-posta, SMS ve push bildirimi** için harici bir gönderim servisi gerekir; uygulama
  içi bildirimler çalışır.
- **Trafik ve yol süresi hesabı** harici sağlayıcı ayarı ister.
- Demo başlatıcısı yalnızca yerel kullanım içindir; canlı ortama uygun değildir.

## Ekip

| Kişi | GitHub | Sorumluluk |
| --- | --- | --- |
| Beyza | [@beysatavli](https://github.com/beysatavli) | Backend ve API, entegrasyon |
| Gamze | [@gamzematt](https://github.com/gamzematt) | Veritabanı tasarımı ve SQL |
| Melike | [@melikenur13](https://github.com/melikenur13) | Firma ve yönetici panelleri |
| Selma | [@selmaozc](https://github.com/selmaozc) | Müşteri mobil uygulaması |

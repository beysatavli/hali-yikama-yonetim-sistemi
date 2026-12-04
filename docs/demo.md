# Demo 0.1 — yerel tarayıcı

## Develop birleştirme provası

`integration/develop-sunum` dalı `develop` geçmişiyle beraber
Gamze'nin SQL 70–71 korumalarıyla yeni SQL 76 korumalarını, Selma'nın firma yorumu ve şikâyet
ekranlarını ve birleşik prova panellerini içerir. Kurulum SQL 01–76 ve
beş backend SQL adımını uygular.

Birleşik demo çalışırken iki API akışı ayrı kurgusal siparişlerle sınanabilir.

```bash
.venv/bin/python scripts/demo_smoke.py --through-delivery
.venv/bin/python scripts/demo_smoke.py --through-return
```

İlk akış kesin teklif kabulü, demo ödemesi, halı bazında kalite kontrol,
QR teslimi ve müşteri onayıyla `delivered` olur. İkinci akış teklif reddi,
kurye QR kaydı ve müşteri onayıyla `returned` olur. Geri teslim kontrolü
ödeme denemesi oluşmadığını ve siparişin yıkamaya girmediğini doğrular.

## 25 Kasım birleşik prova

Yerel `integration/birlesik-demo-prova` dalı backend `d99e95e`, SQL
`gamze/5b8c835`, Flutter `selma/9d39220` ve React panelleri
`melike/e96b55d` kaynaklarını birleştirir. Flutter paket kilidi yerel SDK ile
çözümlendi. Demo kendi PostgreSQL kümesini ve aşağıdaki loopback portlarını
kullanır.

Temiz kurulumda SQL 01–69 ve dört backend adımı çalıştı. Kurgusal sipariş
**#5** ön fiyat ve alımdan sonra kesin teklif, simüle ödeme, kalite kontrol,
QR teslimi ve müşteri onayıyla `delivered` durumuna geçti. Chrome'da müşteri
ve firma ekranları teslim sonucunu gösterdi. Admin API aynı siparişi
doğruladı. Admin panelinin Firma Yönetimi gerçek kaydı gösterdi.

PostgreSQL üzerinde **511 backend testi** ve **2 SQL regresyonu** geçti.
**26 Flutter**, **24 firma paneli** ve **4 admin paneli** testi geçti.
Üç arayüz derlendi. React panellerinin lint kontrolleri ve Flutter analizi
temizdi. Npm bağlantısında sertifika doğrulaması başarısız olduğu için panel
testleri daha önce kurulmuş bağımlılıklarla yapıldı. Firma panelindeki altı
geliştirme bağımlılığının sürümü kaynak kilidinden farklıydı.

### Sunum ekranlarının doğrulaması

Kurye hesabı **Görevlerim** ekranında kendi görevlerini görür. Müşteri teslim
kodunu Flutter ekranından kopyalayabilir. Kurye kodu **Teslim QR kodu** alanına
yapıştırır veya tarayıcı destekliyorsa kamerayla okur. Panel her halının
kanıtı kaydedildiğinde **Görevi Tamamla** işlemini açar. Sipariş müşteri
onayıyla kapanır.

Chrome'da sipariş **#6** için müşteri kodu kuryeye aktarıldı. Kurye görevi
**#5**, bir QR kanıtıyla tamamlandı ve müşteri onayıyla sipariş teslim edildi.
Admin panelinde aynı siparişin geçmişi, kullanıcılar ve dönem raporu açıldı.
Kurgusal şikâyet **#1** incelemeye alındı ve karar PostgreSQL'den doğrulandı.
Kamera seçeneği tarayıcı desteğine bağlıdır. Bu provada kod kopyalama akışı
kullanıldı.

### Yol ve görsel analiz doğrulaması

Rota API'si randevu pencerelerini kuş uçuşu, OSRM yol süresi veya Google Routes
trafik tahminiyle hesaplayabilir. Yol modu iki örnek koordinatla gerçek OSRM
yanıtı üzerinden doğrulandı. Trafik ve görsel analiz bağdaştırıcıları kontrollü
sağlayıcı yanıtlarıyla sınandı. Demo fotoğraf gönderim ayarı kapalı başlar.
Canlı model doğruluğunu ölçmek için etiketli görseller ve sağlayıcı ayarı
gereklidir. Ayrıntılar [Backend ve API rehberinde](../backend/README.md).

### Sunumda fotoğraf analizi

Yerel demo API'si çalışırken kurgusal halı görseliyle izin ve analiz
geçmişi akışı anahtarsız sınanabilir.

```bash
.venv/bin/python scripts/demo_smoke.py --photo-analysis
```

Komut müşteri fotoğrafı yükler, AI izni verilmeden firma analiz isteğinin
403 döndüğünü doğrular ve izin sonrasında simüle leke sonucunu kaydeder.
İzin geri çekildiğinde yeni analiz yine 403 döner. Terminal çıktısındaki
`history_path`, [Swagger](http://127.0.0.1:8000/docs) üzerinden demo firma
oturumuyla kaydedilen sonucu göstermek için kullanılabilir.

Çıktıdaki model adı `demo-simulated-photo-analysis` ve mod `simulation`
olarak görünür. Leke bölgesi ve güven sayısı kurgusaldır. Canlı model
ölçümü için sağlayıcı ayarları ve etiketli fotoğraflar gerekir.

Gemini ayarları `backend/.env` dosyasında tanımlanıp demo API'si yeniden
başlatıldığında aşağıdaki komut aynı kurgusal görseli çalışan API üzerinden
gerçek Gemini analizine gönderir. Çıktıda `mode: gemini` ve sağlayıcı sürümü
görünür. [Gemini ayarları](../backend/README.md#gemini-ile-gerçek-fotoğraf-analizi)

```bash
.venv/bin/python scripts/demo_smoke.py --gemini-photo-analysis
```

### Firma randevuları, araçlar ve görev atama

Firma panelinden randevu onaylama, reddetme, iptal etme ve müşteriye alternatif
saat önerme işlemleri yapılır. Alım, teslimat ve geri teslim saat aralıkları
açılabilir. Kapasite ve saat aralığının açık veya kapalı durumu API'ye kaydedilir.
Araçlar eklenebilir, güncellenebilir ve arşivlenebilir.

Chrome'da sipariş **#7** için alım randevusu **#10** onaylandı. Alım planlandı
ve yeni **34PROVA07** aracı Demo Kurye'yle birlikte görev **#6**'ya atandı.
Sipariş, randevu, araç ve görev kayıtları PostgreSQL'de doğrulandı.

### Tesis, kesin teklif ve kalite kontrolü

Firma panelinde **Sipariş Yönetimi → Detay → Tesis işlemlerini aç**
yolundan tesise kabul, halı bazında fiziksel kontrol ve kesin teklif
hazırlanır. Gönderilen teklif müşteri onayını bekler. **Yıkama Operasyonları**
ödeme doğrulamasını ve sunucunun izin verdiği adımları gösterir. Her halının
güncel kalite sonucu başarılı olduğunda paketleme açılır.

Chrome'daki izole provada firma 6 m² fiziksel kontrol kaydetti ve ₺840,00
kesin teklif gönderdi. Müşteri kararı ile demo ödeme kaydı API üzerinden
hazırlandı. Firma ekrandan yıkama, kurutma, kalite kontrol ve paketlemeyi
tamamlayıp siparişi `ready_for_delivery` durumuna taşıdı. Kontrol, teklif
ve kalite kayıtları API'den tekrar okundu. Firma panelinin 30 testi, lint
ve derleme kontrolleri geçti.

### Firma finans kayıtları

Firma sahibi veya yöneticisi **Ödemeler** menüsünde kendi firmasının ödeme,
iade, komisyon ve hakediş kayıtlarını görür. Brüt tahsilat özeti sunucuda
hesaplanır. Ödeme denemesinin doğrulama durumu ve hakedişin işlem durumu
ayrı ayrı gösterilir.

Chrome provasındaki kurgusal kayıtlarda iki doğrulanmış ödeme için
₺1.680,00 brüt tahsilat, ₺25,00 kısmi iade, ₺84,00 komisyon ve
₺50,00 bekleyen hakediş doğrulandı. Firma panelinin 34 testi geçti.

### Firma personel yönetimi

Firma sahibi veya yöneticisi **Personel Yönetimi** menüsünde mevcut bir
hesabı kullanıcı numarasıyla firmaya ekleyebilir. Görev atama, görev kaldırma
ve aktiflik değişiklikleri API'ye kaydedilir. Yönetici ataması firma sahibine
açıktır. Kaldırılan görevler ayrıntıda geçmiş olarak görünür.

Chrome provasındaki kurgusal personel adayı firmaya operasyon personeli
olarak eklendi. Kalite kontrol görevi atandı ve kaldırıldı. Üyelik
pasifleştirildikten sonra yeniden etkinleştirildi. API ve yeni oturum
operasyon görevinin etkin, kalite görevinin geçmişte olduğunu doğruladı.
37 firma paneli testi ile 57 personel ve araç API testi geçti.

### Firma raporları

Firma sahibi veya yöneticisi **Raporlar** menüsünde haftalık, aylık,
yıllık ve özel tarih aralığı seçebilir. Sipariş durum filtresi adetleri
değiştirir. Finans toplamları seçili dönemde gerçekleşen hareketleri gösterir.

Chrome provasındaki kurgusal firma kayıtlarında iki yeni sipariş,
bir teslim, ₺1.680,00 brüt tahsilat, ₺84,00 komisyon ve ₺25,00 tamamlanmış
iade görüldü. Haftalık tarih sınırı ve teslim durum filtresi kontrol
edildi. 39 firma paneli ve 526 backend testi geçti.

### Admin kampanyaları ve bildirim şablonları

**Kampanyalar ve Bildirimler** menüsünden platform veya onaylı firma
kampanyası oluşturulabilir. Taslak düzenleme ve durum değişiklikleri API'ye
kaydedilir. Arama, durum filtresi ve sayfalama sunucuda uygulanır.

Bildirim şablonları kanal ve etkinlik durumuna göre listelenir. Yeni
şablonlar pasif kaydedilir. Önizleme, girilen örnek değerleri
API'de şablona uygular ve metni ekranda gösterir.

Chrome provasındaki kurgusal kampanya düzenlendi, etkinleştirildi ve
duraklatıldı. Pasif bildirim şablonunda sipariş numarası ile müşteri adı
önizlendi. Sonuçlar API'den okundu. 527 backend ve 10 admin paneli testi geçti.

## 19 Kasım entegrasyon doğrulaması

`integration/demo-nov19` dalı ön fiyat backend'ini, Selma'nın `8eed536`
müşteri sürümünü ve Melike'nin `e96b55d` sürümündeki admin başvuru yönetimi
ile firma profilini bir araya getirir.

- Temiz SQL 01–44 kurulumu ve ayrı PostgreSQL'de **430 backend testi** geçti.
- Flutter analizi temiz, **26 test** ve release web derlemesi başarılı.
  React panellerinin lint ve derlemeleri ile **4 admin testi** geçti.
- Chrome'da admin başvurusu onay ve reddi ile firma profil düzenlemesi
  denendi. Sonuçlar aynı geçici PostgreSQL'i kullanan API'den tekrar okundu.
- HTTP provasında ön fiyat, alım ve tesis kontrolünden sonra iki ayrı sipariş
  kesin teklif kararıyla `awaiting_payment` ve `price_rejected` durumlarına
  geçti. Her iki siparişte ön fiyat geçmişi korundu.

Melike'nin fiyat yönetimi sözleşmesiyle hizmet bölgelerinin uyumu ve diğer
admin ekranlarının veri bağlantıları [#49](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/49)
kapsamında açık. Flutter uygulaması Chrome'da açıldı. Müşteri sipariş
akışının bu koşudaki doğrulaması HTTP ve Flutter testleriyle yapıldı.

## Önceki demo doğrulaması

16 Kasım 2026 kontrolünde Selma'nın `a60bad2` ve `a3b3514` commit'leri geçmişiyle
birleştirildi. Kalıcı müşteri oturumu ve sipariş halısına leke bildirimi mevcut.
API adresi ayarı ve enjekte edilebilir HTTP istemcisi korunur. Yeni oturum/leke
çağrıları aynı istemciyi kullanır. Flutter SDK'nın çözümlediği kilit dosyasıyla
analiz temiz, **23 test** ve release web build başarılı. Ayrı PostgreSQL üzerinde
demo backend paketi **301 passed, 1 warning** verdi.

Mevcut yerel demo çalıştığı için ek doğrulama ayrı geçici PostgreSQL ve
8011/5174/8081 portlarında yapıldı. Bu test sürecinde kurulumun sabit port
koruması, yalnızca aynı geçici veritabanının 55473 portunu kabul edecek biçimde
bellekte uyarlandı. Depodaki başlatıcı standart 55440 port korumasını kullanır.
Alım smoke testi geçici sipariş #1 ile başarılı. Chrome'da müşteri oturumu
sayfa yenilendikten sonra korundu. Sipariş #2 formdan açıldı ve kahve/orta/sol
köşe leke bildirimi kaydedildi. Kayıt müşteri API'sinden tekrar okunarak doğrulandı.
Android/iOS cihaz kontrolü bu koşuda yapılmadı.

Bu sürüm, SQL/backend/Flutter/React çalışmalarını tek yerel ortamda buluşturur.
Gerçek API ve PostgreSQL üzerinden **müşteri siparişi → karşılıklı randevu onayı →
kurye/araç atama → fiziksel alım bildirimi → tesis kontrolü → kesin teklif →
müşteri kararı** gösterilir.

## Çalıştırma

macOS/Linux üzerinde PATH içinde Python, Node/npm, Flutter ve PostgreSQL'in
`initdb`/`pg_ctl` araçları bulunmalı. Doğrulanan ortam: backend Python 3.13,
başlatıcı Python 3.14, Node 24, Flutter 3.47.5 / Dart 3.13.4, PostgreSQL 16.
Flutter projesi Dart `^3.13.4` ister. İlk çalıştırmada paket indirmek için internet gerekir.

Repo kökünde:

```bash
python3 scripts/demo.py start
python3 scripts/demo.py status
```

| Ekran | Adres |
| --- | --- |
| Müşteri (Flutter web) | http://127.0.0.1:8082 |
| Firma / kurye (React) | http://127.0.0.1:5183 |
| Admin (React) | http://127.0.0.1:5184 |
| API / Swagger | http://127.0.0.1:8000/docs |

İlk açılış üç arayüzü derler. Sonraki açılış kaynaklar değişmişse yeniden derler.
Kod değişikliklerinden sonra:

```bash
python3 scripts/demo.py stop
python3 scripts/demo.py start
```

Gerekirse `start --rebuild` ile derlemeyi zorlayın. Tarayıcıyı yenileyin; müşteri
uygulamasında yeniden giriş gerekebilir. `stop` yalnızca başlatıcının kendi
servislerini kapatır ve kayıtları korur. Dolu portta başka süreçleri sonlandırmaz.

## Kurgusal hesaplar

Tüm ilk kurulum hesaplarında parola **`Demo12345!`**. Önceden oluşturulmuş hesapların
parolaları yeniden kurulumda değiştirilmez.

| Hesap | Telefon | Kullanılacak ekran |
| --- | --- | --- |
| Müşteri | 5552000001 | Müşteri |
| Firma sahibi | 5552000002 | Firma |
| Kurye | 5552000003 | Firma, ayrı sekme |
| Personel adayı | 5552000004 | Müşteri / Profil'de kullanıcı numarası |
| Yönetici | 5552000099 | Admin |

Örnek firma **Moda Halı Bakım**, araç **34DEMO01**. Müşterinin iki halısı ve
önümüzdeki yedi gün için 10:00–12:00 alım aralıkları oluşturulur. Kapasite dolarsa
firma **Randevular → Saat Aralıkları** ekranından yeni aralık açabilir. Saatler tarayıcının yerel saatine
göre görünür; örnek saatler Europe/Istanbul için hazırlanır.

## Beş dakikalık gösterim

1. Müşteri ekranında giriş yapın, Moda Halı Bakım → **Sipariş Ver**.
2. Halıyı, uygun alım saatini, İstanbul/Kadıköy ve kurgusal açık adresi seçin.
   **Fiyatı Hesapla** ile ön fiyatı alın ve **Siparişi Onayla** ile talebi gönderin.
   Firma detayından geri dönüp **Siparişlerim** sekmesinde yeni siparişi açın.
   Detayda firma onayı beklenir. Saat kaydı başarısız olursa
   aynı sipariş detayından tekrar saat seçilir; ikinci sipariş açılması gerekmez.
3. Ayrı sekmede firma sahibiyle giriş yapın. **Randevular → Onayla** seçeneğiyle
   randevuyu onaylayın. Ardından **Alımı Planla** ile sipariş durumunu güncelleyin.
4. **Araç ve Teslimatlar → Taşıma Görevleri → Görev Ata** üzerinden onaylanan
   randevuyu, Demo Kurye'yi ve 34DEMO01 aracını seçip atamayı kaydedin.
5. Yeni bir sekmede firma adresine kurye hesabıyla giriş yapın. **Görevlerim →
   Görevi Başlat → Halıları Teslim Aldım**. Kurye yalnızca kendi görevlerini görür.
6. Müşteri sipariş listesine dönüp siparişi yeniden açın. **Halılar teslim alındı**
   görünür. Müşteri liste/detay ekranları aşağı çekilerek de yenilenebilir.
   Firma ve kurye ekranlarında **Yenile** ile güncel kayıtlar okunur.
7. Firma hesabında **Tesis ve Teklifler** menüsüne geçip aynı siparişi seçin.
   **Tesise kabul et → Fiziksel kontrolü başlat** ile her halının ölçü/tür/leke
   ve kondisyonunu kaydedin.
8. Teklif taslağı açın. Her halıya son kontrolüne bağlı yıkama kalemi ekleyin;
   m² miktarı kontrolden gelir, birim fiyatı girin. Teklifi müşteriye gönderin.
9. Müşteri sipariş detayını yenileyip kesin fiyatı kabul veya reddetsin.
   Kabulde **ödeme bekleniyor**, rette **fiyat reddedildi** görünür. Firma
   panelindeki teklif geçmişinde müşteri kararı ve gerekçesi gösterilir.

Tesis akışının rolleri, taslak düzeltme, teklif revizyonu ve sınırları
[tesis ve teklif rehberinde](facility-quotes.md) açıklanır.

Firma oturumları sekme bazlıdır; firma ve kurye aynı anda açık kalabilir.
Yeni görev verilen personel tekrar giriş yapmalıdır.

Firma sahibi ve yöneticisi **Firma Ayarları** ekranında seçili firmanın adını,
telefonunu, e-postasını ve açıklamasını kaydedebilir. Yönetici hesabıyla admin
panelindeki **Firma Yönetimi** ekranında başvurular listelenir ve bekleyen bir
başvuru onaylanabilir veya reddedilebilir.

Firma sahibi veya yöneticisi **Hizmet Bölgeleri** ekranında katalogdan il ve
ilçe seçerek bölge ekleyebilir. Kayıtlı bir bölge için **Düzenle** ile alım,
teslim ve koşullu geri teslim ücretleri veya hizmet durumu değiştirilebilir.
Ücret değişikliğinin müşteri ön fiyatına yansımasını görmek için aynı ilçede
yeniden **Fiyatı Hesapla** seçilir. Önceki ön fiyatla sipariş gönderilirse API
yeniden hesaplama ister. Koşullu geri teslim ücreti ayrı görünür, ön fiyat
toplamına katılmaz.

Kesin teklifi reddeden müşteri geri teslim saati seçebilir. Firma
**Randevular → Saat Aralıkları** ekranında **Geri teslim** türüyle saat açar ve müşterinin
talebini onaylar. **Araç ve Teslimatlar** ekranında kurye ile araç atanır.
Atanmış kurye kendi **Görevlerim** ekranında geri teslimi başlatır ve görevi
QR kanıtıyla tamamlar. Kurye bildirimi randevuyu `completed` yapar. Müşteri
teslimi onayladığında sipariş `returned` olur.

Yıkama ve kalite adımlarından sonra **Teslimata hazır** sipariş için firma
**Randevular → Saat Aralıkları** ekranında **Teslimat** türüyle saat açar. Müşteri sipariş
detayından saat ister. Karşılıklı onaydan sonra firma kurye ve araç atar.
Kurye **Görevlerim** ekranında **Görevi Başlat** seçeneğini kullanıp QR kanıtlarını
kaydeder ve **Görevi Tamamla** ile görevi kapatır. Müşteri sipariş detayı kurye görevinden sonra
**Müşteri teslim onayı bekleniyor** durumunu gösterir.

**Halı ve Fiyat Yönetimi** ekranında firma sahibi veya yöneticisi halı türü,
leke işlemi ve ek hizmet tarifelerini düzenleyebilir. Halı yıkama m² başına
fiyatlandırılır. Halı tarifesi ve seçilen ek hizmetin tarifesi yeniden
hesaplanan müşteri ön fiyatına yansır. Leke türü tarifesi ayrı kaydedilir.
Müşteri leke beyanı otomatik leke işlem ücreti oluşturmaz.

## Veriler ve kapsam

Başlatıcı yalnızca loopback üzerinden `55484` portunda ayrı PostgreSQL kümesi ve
`hali_yikama_demo` veritabanını kullanır. Mevcut `.env` dosyalarına yazmaz.
Veriler, günlükler, süreç numaraları ve yerel rastgele JWT anahtarı Git dışında
`.demo/` altında tutulur. SQL 01–76 ve beş backend adımı kurulum günlüğü ve dosya özetleriyle izlenir.
Kurulu bir SQL dosyası değişirse başlatıcı kayıtları koruyarak durur. Örnek hesap, halı,
araç ve aynı gün/saat kayıtları tekrar eklenmez; tarihler ilerledikçe yeni günler açılır.

Bu başlatıcı aynı bilgisayardaki yerel demo içindir. Örnek parola ve yerel PostgreSQL
kurulumu canlı ortama taşınmaz. `stop` veri silmez; otomatik sıfırlama komutu yoktur.

Taslağa göre kesin fiyat tesiste fiziksel kontrol sonrasında müşterinin onayına
sunulmalıdır. Alım bildirimi görev ve randevuyu `completed`, siparişi `picked_up` yapar;
ödeme veya yıkama onayı oluşturmaz. Genel taşıma `/status` API'si görevi
tamamlarken bağlı randevuyu da tamamlar. Ayrı ve yetkili
`POST /api/transport-tasks/{id}/complete-pickup` bu üç kaydı
tek transaction'da günceller. SQL 43 durum geçmişini kaydeder;
`GET /api/transport-tasks/{id}/history` yetkili kullanıcıya bu geçmişi sunar.
`GET /api/transport-tasks/{id}/context`, yetkili firma
personeline veya atanmış kuryeye görev adresi ve randevu bağlamını sağlar.

Bu sürüm, teklif kararını ve ret sonrasında kurye görevinin tamamlanmasını gösterir.
Müşteri uygulaması Selma'nın kayıt, randevu
geçmişi/iptali, firma önerisini onaylama/reddetme, kesin teklif kararı ve
geri teslimat/teslimat saati seçme ekranlarını da içerir. Kesin teklif ekranı
backend'de gönderilmiş kesin teklif bulunduğunda açılır. Firma menüsündeki
Tesis ve Teklifler ekranı kontrol, taslak, gönderim ve gerekçeli revizyonu sunar.
Gerçek ödeme, fotoğraf/kanıt ekran bağlantıları, AI analizi, FCM, kalan admin
ekranlarının veri bağlantıları ve firma yıkama/kalite/son teslimat arayüzleri
sonraki iş paketleridir.
Firma listeleri küçük demo verisi içindir; çok sayfalı operasyon arayüzü sonraki sürüme aittir.

## Doğrulama

Çalışan demoda tekrar edilebilir HTTP kontrolü:

```bash
python3 scripts/demo_smoke.py
```

Her çalıştırma **bir kurgusal ön fiyat, sipariş ve alım** ekler ve kayıtları
gösterim için korur. Yalnız bu kopyanın API sürecini ve demo hesaplarını
kullanır. Simüle ödeme, kalite kontrol ve QR teslimini de doğrulamak için
depo kökünde `.venv/bin/python scripts/demo_smoke.py --through-delivery`
çalıştırılır.

Backend testleri uygulama veritabanını kullanmaz. PostgreSQL değişkeni verildiğinde
benzersiz geçici test veritabanları kurup sadece onları kaldırır; yerel demoyu önce açın:

```bash
cd backend
DATABASE_URL=sqlite:// JWT_SECRET_KEY=local-demo-test-key-only \
TEST_POSTGRES_ADMIN_URL=postgresql://demo_user@127.0.0.1:55484/postgres ../.venv/bin/python -m pytest -q
```

Flutter: `cd frontend` ardından `flutter analyze`, `flutter test`.
Firma paneli: `cd firma-panel` ardından `npm run lint`, `npm run build`.
Admin prototipi: `cd admin-panel` ardından `npm ci`, `npm run build`.
Tarayıcıda yukarıdaki adımlar ayrıca elle doğrulanmalıdır.

### 30 Kasım ortak PostgreSQL provası

İzole demo kopyasında kurulum 84 adımı uyguladı. Dört regresyon dosyası PostgreSQL’de `ON_ERROR_STOP=1` ile geçti ve test verilerini `ROLLBACK` ile geri aldı.

- [SQL 54](../database/tests/54_orders_paid_before_service_guard.sql) kabul ve doğrulanmış ödeme olmadan yıkamaya geçişi engeller.
- [SQL 60](../database/tests/60_quote_item_inspection_version_guard.sql) aynı halıya ait kesin teklif kalemlerinin tek fiziksel kontrol sürümünü kullanmasını sağlar.
- [SQL 69](../database/tests/69_appointment_actor_authorization.sql) randevu açma ve onay yetkisini müşteri ve firma rollerine göre denetler.
- [SQL 70](../database/tests/70_accepted_order_scope_and_address_history.sql) kabul sonrası kapsamı kilitler ve izinli adres değişikliklerini geçmişe yazar.
- [SQL 71](../database/tests/71_accepted_quote_evidence_immutability.sql) kabul edilmiş teklifin dayandığı fotoğraf, dosya, leke/hasar ve bağlantı kanıtlarını sabitler.
- [SQL 76](../database/tests/76_quote_pricing_and_revision_guards_test.sql) ölçü/tarife NaN değerlerini, aynı halının leke ücretinin iki yoldan alınmasını ve kopuk teklif revizyon zincirlerini reddeder.

Demo çalışırken depo kökünde SQL testlerini yeniden çalıştırın. Adres yerel demo başlatıcısının varsayılan PostgreSQL portunu kullanır.

```bash
(
  for test_sql in database/tests/*.sql; do
    psql -X -v ON_ERROR_STOP=1 \
      -d postgresql://demo_user@127.0.0.1:55484/hali_yikama_demo \
      -f "$test_sql" || exit 1
  done
)
```

PostgreSQL testleri etkin olarak backend paketi **568 test geçti, 1 uyarı** verdi. HTTP provası normal QR teslimini, teklif reddi sonrası geri teslimi, demo ödeme yeniden denemesini, simüle fotoğraf analizini ve firma sipariş kotasını doğruladı. Admin panelinde 15, firma panelinde 48 test geçti. İki panel de lint ve derleme kontrollerini geçti.

Takip [teslim kanıtı #10](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/10) ve [veri bütünlüğü #16](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/16).

15 Kasım 2026 Selma entegrasyonu doğrulaması (SQL 01–40):

- Flutter analizi temiz; demo API adresiyle **18 test** ve yerel kaynaklarla
  release web build başarılı.
- Selma'nın 12 ekran/model testi korundu; 6 HTTP sözleşme testi sipariş/not/adres,
  aynı siparişe yeniden saat talebi, alım/teslimat/geri teslimat saatleri,
  randevu kararı/iptali, teklif kararı ve kayıt/girişi kontrol eder.
- Chrome'da müşteri formundan sipariş **#3** açıldı; firma onayı/kurye/araç ataması,
  ayrı kurye oturumunda alım ve müşterinin sipariş detayında `picked_up`
  karşılığı **Halilar teslim alindi** gözlemlendi.
- `python3 scripts/demo_smoke.py`, ayrı kurgusal sipariş **#4** ile başarılı.
  Kayıtlar demo veritabanında korundu. Teklif kararı için bu doğrulamada
  gerçek tarayıcı/ödeme akışı çalıştırılmadı; istemci HTTP sözleşmesi test edildi.

15 Kasım 2026 SQL 01–44 ortak backend entegrasyonu:

- Tam backend paketi ayrı PostgreSQL ortamında **301 passed, 1 warning**.
- Başlatıcı 44 sıralı SQL dosyasını denetler. Mevcut SQL 01–40 demo veritabanının
  yedeği `.demo/backups/` altında alındı; yalnızca 41–44 eklendi. Eski tablo
  kayıt sayıları ve sipariş/randevu/görev durumları değişmedi.
- Yükseltme, tekrar çalıştırma ve kurulum hash uyuşmazlığı ayrı geçici
  veritabanıyla regresyona alındı. Önceden oluşmuş görevlere geçmiş uydurulmaz;
  SQL 43 sonrası gerçekleşen geçişler kaydedilir.
- Güncel `scripts/demo_smoke.py`, sipariş **#5** ile sipariş `picked_up`, görev
  ve randevu `completed`, geçmiş `assigned → in_progress → completed` sonucunu
  doğruladı. Demo kayıtları korundu.
- Bu entegrasyonda Flutter/firma/admin kaynakları değiştirilmedi; Selma'nın
  müşteri akışı ve mevcut alım bağlamı uçları korundu.

## Ekip incelemesi

Takip: [Issue #29](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/29).
`demo/0.1` dalı `develop` tabanına SQL #19, backend #1, randevu #26, personel/araç
#28, firma/admin #22 ve müşteri #23 çalışmalarını merge commit'leriyle alır; kaynak
dalların commit geçmişleri korunur. `develop` hedefli demo PR'ı ekip incelemesine
açılır. Bu demo hazırlığında diğer PR ve Issue durumları değiştirilmez.

Selma'nın [PR #30 incelemesi](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/30#pullrequestreview-5907155609)
doğrultusunda `selma/85d844a` demo dalına birleştirildi. Müşteri modelleri,
ekranları, widget'ları ve mevcut ekran testlerinde Selma'nın sürümü esas alındı.
Eski demo `CustomerOrder`/sipariş ekranları kaldırıldı. API servisinde demo için
`--dart-define=API_BASE_URL=...` ve HTTP test desteği korundu; web başlığı/dili
uyarlandı. Kaynak `selma` dalında değişiklik yapılmadı.

SQL/backend ortak tabanı `gamze/60839d3` ve yerel `beyza/6d5d912` geçmişleriyle
birleştirildi. Ekip teslim planı ve ilerleme [Issue #35](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/35)
üzerinde takip edilir.

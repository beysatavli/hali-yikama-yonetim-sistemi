# 2 Aralık 2026 teslim planı

15 Kasım 2026 değerlendirmesi. Kaynak: `Akilli_Hali_Yikama_Hizmet_Platformu_Proje_Taslagi.docx`.
Beyza'nın belirttiği teslim ölçütüne göre Word dosyasındaki bütün kapsam zorunludur.
Bu plan özellikleri kapsam dışına çıkarmaz. Aşağıdaki tarihler önerilen ekip hedefleridir;
günlük çalışma kapasitesi ve dış servis erişimleri bilinmediği için teslim garantisi değildir.

Ortak ekip takibi ve bildirim: [GitHub Issue #35](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/issues/35).
Gamze, Melike ve Selma bu kayıtta etiketlendi; önerilen iş bölümü ve engeller
aynı kayıt üzerinden netleştiriliyor.

## Mevcut durum

- `demo/0.1`: Selma'nın müşteri uygulaması ve firma/kurye paneli korunarak
  Gamze'nin SQL 01–44'ü ile yerel `beyza` backend uyarlaması birleştirildi.
  Güncel birleşik backend paketi **301 test** ile geçti. Smoke sipariş #5,
  görev/randevu tamamlama, sipariş güncellemesi ve üç geçmiş kaydını doğruladı.
- Bu demoda 16 Kasım kontrolünde Flutter analiz/build başarılı ve 23 Flutter testi geçti. Aynı
  backend'in önceki PostgreSQL doğrulamasında 285 test geçti.
- `beyza` / `6d5d912`: SQL 01–44 sözleşmesi, görev/randevu tamamlama ve
  görev geçmişi dahil birleşik backend; 16 Kasım'da 290 test geçti ve bekleyen
  altı commit GitHub'a pushlandı. Bu sayılar farklı dallara aittir; toplanamaz.
- Mevcut demo SQL 01–40'tan yedek alınarak 01–44'e yükseltildi; önceki kayıt
  sayıları ve sipariş/randevu/görev durumları korundu. Kaynak dallar ve `develop`
  değiştirilmedi. Ortak tabanın ekip incelemesi devam ediyor.
- `feat/facility-inspection-quotes` üzerinde firma tesis kabulü, sürümlü fiziksel
  kontrol, teklif taslağı/kalem düzeltme, gönderim ve gerekçeli revizyon ekranı
  hazırlandı. Müşterinin kabul/ret akışı tarayıcıda doğrulandı. Ortak `demo/0.1`
  tabanına PR ile alınacak. [Kullanım ve doğrulama](facility-quotes.md).
- Ödeme, fotoğraf/AI, genel bildirim, değerlendirme/şikâyet ve finans modülleri
  uçtan uca hazır değil. Admin panelindeki örnek veriler gerçek entegrasyon değildir.
- SQL tablosu, durum enum'u veya tasarım ekranının bulunması bir gereksinimin
  tamamlandığı kabul edilmez. Çalışan işlem ve doğrulama kanıtı gerekir.

## Word kapsamının çalışma paketleri

Bu tablo ilk envanterdir. Her satırdaki alt maddeler ayrı kabul maddelerine
ayrılmalı; özellikle 26, 27 ve 29 tek bir görev olarak kapatılmamalıdır.

| Word maddeleri | Çalışma paketi | Gözlenen durum | Tamamlanması gerekenler |
| --- | --- | --- | --- |
| 1, 2, 30 | Üç kullanıcı yüzeyi, roller, güvenlik | Kısmi | Bütün rollerin gerçek işlemleri, admin oturumu, izin/veri koruma tasarımı ve kritik kayıt bütünlüğü |
| 3 | Firma keşfi ve karşılaştırma | Liste/tarife; feature dalında ilçe, süre, fiyat ve müsaitlik API'si var | Müşteri/firma ekranları, tam il/ilçe verisi, puan/yorum ve diğer karşılaştırma ölçütleri |
| 4, 6, 25 | Dijital halı kartı ve pasaport | Manuel halı/m² ve müşteri halı listesi var | Fotoğraf, servis/ödeme/işlem geçmişi, tekrar sipariş ve bakım hatırlatmaları |
| 5, 29 | AI ve akıllı sistemler | Uygulama entegrasyonu yok | Tür/leke/bölge/kondisyon ön analizi, ölçü tahmini, güven/kullanıcı düzeltmesi, akıllı firma önerisi, talep tahmini ve rota optimizasyonu |
| 7, 8, 9, 10, 26.2 | Leke, ek hizmet, koşullar ve ön fiyat | Feature dalında fotoğraf/kanıt ve otomatik ön fiyat/sipariş API'leri var | Yeni uçların ekran bağlantıları, leke türüne özel ücretlerin kesin teklife entegrasyonu, tarihli koşul kabulü ve kalan fiyat kuralları |
| 11, 12, 26.3 | Randevu, adresten alım, personel/araç | Alım senaryosu doğrulandı | Firma alternatif saat arayüzü, adet kontrolünün kaydı, tam kapasite/rota kapsamı ve sonraki lojistik adımları |
| 13, 14, 15, 16 | Tesis kontrolü, revizyon, mutabakat ve kanıt | API ve müşteri teklif ekranı var | Firma kontrol/teklif ekranı, leke/hasar/fotoğraf bağları, tek kontrol sürümü, kabul edilmiş kanıtın korunması ve genel işlem geçmişi |
| 17, 26.4, 31 | Ödeme, komisyon, hakediş ve gelir modeli | SQL ve örnek ekranlar var | Sağlayıcı entegrasyonu, doğrulanmış sonuç, tekrar bildirim/başarısız ödeme/iade, finans raporları; abonelik, öne çıkarma, SaaS ve kurumsal kapsamın kabul maddeleri |
| 18, 19, 20, 21, 26.1 | QR, yıkama, kalite ve fotoğraf | Takip UUID'si/durum kodları var | QR üretme/okutma, halı bazlı operasyon kayıtları, kalite kontrol ve yeniden işlem, öncesi/sonrası fotoğraf |
| 15.2, 22, 23 | Teslimat, geri teslimat ve bildirim | Randevu/görev temeli ve müşteri saat ekranı var | Firma/kurye teslimat akışı, teslim doğrulaması, ret sonrası işleme alınmadan geri teslimat ve olay bildirimleri |
| 24, 27, 28 | Değerlendirme, admin ve uyuşmazlık | Admin prototip ekranları var | Tamamlanan siparişe bağlı yorum/puan, firma cevabı, moderasyon, şikâyet zaman çizelgesi, evrak, içerik, kampanya ve parametrelerin gerçek API bağlantıları |
| 32 | İki tam sipariş yaşam döngüsü | Alıma kadar gerçek gösterim var | Kabul → ödeme → işlem → teslim ve ret → işlem uygulanmadan geri teslim senaryolarının tamamı |
| 33, 34, 35 | Mimari, ayırt edici özellikler ve sunum | Taslak, ER ve bazı UML çıktıları var | Çalışan sürümle tutarlı mimari/UML, her iddia için kanıt, bireysel katkılar ve sunum anlatımı |

## İlk teknik adım

Ortak entegrasyon tabanını tamamlayıp firma tesis kontrolü ve kesin teklif
akışını açmak. Yeni işlere bu tabandan ayrı feature dallarıyla devam etmek.

1. **Tamamlandı:** Gamze'nin SQL 41–44 değişiklikleri ve yerel `beyza` uyarlaması
   demo entegrasyonuna alındı; alım `context` / `complete-pickup` uçları korundu.
2. **Tamamlandı:** SQL 01–44 üzerinde alım, görev/randevu tamamlama, iptal ve
   geçmiş regresyonları birlikte doğrulandı. Demo verileri sıfırlanmadı.
3. İncelemeleri ve bağımlı PR'ların tabanlarını ekipçe netleştirip ortak
   `develop` sürümünü oluşturmak. Kaynak katkı geçmişlerini korumak.
4. **Feature dalında tamamlandı, entegrasyon incelemesi bekliyor:** firma
   panelinde tesise kabul → fiziksel kontrol → kesin teklif hazırlama/gönderme;
   müşteride kabul/ret. Fotoğraf/kanıt alt maddeleri bu adıma dahil edilmedi.
5. Fotoğraf/kanıt, ödeme ve audit sözleşmelerini bu akışla birlikte tanımlamak;
   kabul/ödeme olmadan yıkamaya geçişi açmamak.

## Beyza'nın backend ve API iş sırası

16 Kasım güncellemesinde backend çalışması aşağıdaki sırayla ilerler.

Güncel çalışma sırası kullanıcı isteğiyle ödeme dışındaki hazır SQL modüllerine
çevrildi. Ödeme sağlayıcısı/test hesabı ekip görüşmesini bekliyor.
Gamze önce tablo ve alanları SQL'de tanımlar, Beyza bu adlarla ORM/API'yi uygular.
Yeni kalıcı kayıt gerektiren operasyon ve geri teslim doğrulama işleri bu sırayı izler.

`feat/carpet-tracking-passport` dalında mevcut SQL 01–44 ile halı QR/takip,
müşteri hizmet geçmişi ve `carpets.is_active` arşivleme API'leri hazırlandı.
Tam backend paketi 356 testle geçti. Kullanım ve tablo eşleştirmeleri
[Halı takip rehberinde](carpet-tracking.md).

`feat/vendor-discovery-service-areas` dalında SQL 04/06 adlarıyla il/ilçe kataloğu,
firma hizmet bölgesi/ücret yönetimi ve ilçe/tarife/süre/müsaitlik filtreli firma
keşfi API'leri hazırlandı. SQL kaynakları değiştirilmedi. Arayüz bağlantıları,
tam coğrafi katalog ve puan/yorum entegrasyonu bekliyor.
Bu dalın tam backend paketi 392 testle geçti.
[API sözleşmesi ve doğrulama](vendor-discovery.md).

`feat/order-price-estimates` dalında yıkama, seçilen ek hizmetler ve alım/teslim
ücretleriyle önizleme ve siparişle birlikte kalıcı ön fiyat kaydı hazırlandı.
SQL 24 ek hizmet talebi modeli mevcut alan adlarıyla kullanılır. Kullanıcı
kararıyla asgari tutar farkı otomatik eklenmez; koşullu geri teslim ücreti
yalnızca gösterilir. Ödeme ve yeni operasyon şeması gerektirmez. Mobil sipariş
formunun yeni uçlara bağlanması bekliyor. [Ön fiyat sözleşmesi](order-estimates.md).
Bu dalın tam backend paketi 428 testle geçti; yeni pakette 36 test bulunuyor.

| Sıra | Beyza'nın teslim edeceği çıktı | Durum ve bağımlılık |
| --- | --- | --- |
| 1 | Fiziksel kontrol, teklif, karar ve fotoğraf/leke/hasar kanıtı API'leri | Tesis/teklif PR #38'de. Fotoğraf/kanıt API'si `feat/photo-evidence-api` dalında, #39 ile takip ediliyor. SQL 01–44 üzerinde 336 backend testi geçti. |
| 2 | Ödeme başlatma ve doğrulanmış sonuç API'si | Kabul edilmiş teklif tutarı, tek açık deneme ve atomik `paid` geçişi hazır. Ödeme sağlayıcısı ile test hesabı seçilecek ve HTTP tahsilat/bildirim bağlantısı kurulacak. [Ödeme altyapısı](payments.md). |
| 3 | Tekrar ödeme bildirimi, başarısız ödeme/yeniden deneme ve iade | Bildirim tekilleştirme ve kesin başarısızlık/iptal sonrası yeniden deneme altyapıda hazır. Sağlayıcıyla uçtan uca doğrulama ve iade bekliyor. |
| 4 | Halı bazında yıkama, leke işlemi, kurutma, kalite kontrol ve yeniden işlem API'leri | Ödeme ve onay koşulları doğrulanacak. QR, öncesi/sonrası fotoğraf ve operasyon geçmişi bağlanacak. Yeni SQL kayıtları için Gamze'nin veri modeliyle birlikte ilerleyecek. |
| 5 | Teslimat ve teklif reddi sonrası geri teslimat API'leri | Mevcut randevu/kurye/araç tabanı kullanılacak. Kalıcı müşteri teslim onayı için Gamze'nin SQL modeli bekleniyor. Şema hazır olduğunda doğrulama ve sipariş kapanışı aynı akışta test edilecek. |
| 6 | Admin/finans/yorum/şikâyet gibi kalan modüllerin API sözleşmeleri ve entegrasyonu | Word kabul maddeleriyle eşleştirilecek, Melike ve Selma'nın ekranlarına gerçek veri sağlanacak. |
| 7 | İki tam yaşam döngüsü, hata yolları, temiz kurulum ve teknik teslim kanıtları | Kabul → ödeme → işlem → teslim ve ret → geri teslim senaryoları. 28 Kasım–1 Aralık test/prova dönemine hazırlanacak. |

İlk paketin kullanım örnekleri ve yetki tablosu [Fotoğraf ve kontrol kanıtı API'si](photo-evidence.md)
rehberinde. Ödeme sağlayıcısı, müşterinin kart işlemini yürüten banka veya ödeme
şirketidir. Test hesabı gerçek para çekmeden entegrasyonun denenmesini sağlar.

## Takvim

Bugün ile sunum arasında 17 gün var. Son işlev hedefi 27 Kasım; 28 Kasım–1 Aralık
test, düzeltme, kurulum ve prova için ayrılmalı. Bu takvim bütün ekibin eşzamanlı
çalışmasını gerektirir ve mevcut açık kapsam nedeniyle yüksek risklidir.

| Tarih | Ortak hedef ve kontrol noktası |
| --- | --- |
| 15–16 Kasım | Word'ün bütün alt maddelerini iş/sorumlu/kabul testi/kanıt/dal alanlarıyla listelemek. Ortak SQL/backend tabanını tamamlamak. Ödeme ve AI servis erişimlerini başlatmak. |
| 17–20 Kasım | Tesis kontrolü, fotoğraf/kanıt, kesin teklif ve müşteri kararı çalışmalı; ödeme entegrasyonu ilerlemeli. AI, müşteri ek ekranları ve admin işleri aynı tarihlerde paralel yürümeli. |
| 21–24 Kasım | Ödeme → yıkama → kalite → teslimat ve ret → geri teslimat akışlarını tamamlamak. QR, bildirim ve öncesi/sonrası fotoğraf bağlantılarını entegre etmek. |
| 25–27 Kasım | AI/öneri/tahmin/rota, firma karşılaştırma, pasaport, yorum/şikâyet, admin/finans/kampanya ve kalan Word alt maddelerinin kabul kanıtlarını tamamlamak. Bu işler daha önce başlamış olmalı. |
| 28–30 Kasım | Temiz kurulum, gerçek mobil hedef, yetki/ödeme/iptal/çakışma regresyonları, hata düzeltmeleri; UML/ER, katkı belgeleri ve sunum. |
| 1 Aralık | Sunum bilgisayarında tam prova, sürüm etiketi, yedek kurulum ve demo videosu. Yeni özellik eklememek. |
| 2 Aralık | Doğrulanan sürümle sunum. |

## Sorumluluk önerisi

Bu dağılım ekip değerlendirmesine sunulan öneridir; çalışma kapasitesi ve servis
sorumlulukları ortak GitHub takip kaydında netleştirilmelidir.

- Beyza: backend iş akışları, ödeme/entegrasyon, uçtan uca doğrulama ve ortak sürüm.
- Gamze: SQL değişiklikleri, kanıt/audit/finans veri modeli, veri bütünlüğü ve
  PostgreSQL regresyonları. Backend iş yükünün paylaşımı ayrıca belirlenmeli.
- Melike: firma tesis/teklif/operasyon ekranları, gerçek admin bağlantıları,
  finans/şikâyet/kampanya arayüzleri.
- Selma: fotoğraf/AI müşteri akışı, ödeme/QR/bildirim, teslimat/yorum/pasaport,
  mobil cihaz doğrulaması.
- AI ve öneri/tahmin/rota servisleri için ayrıca açık bir uygulama sorumlusu
  belirlemek gerekiyor; bunları otomatik olarak tamamlanmış veya tek kişinin
  boş zamanında yapılacak iş saymamak gerekir.

## Tamamlanma ölçütü ve erken risk kontrolü

Bir madde; ekranı, yetkili API'si, kalıcı verisi, hata yolu ve kabul kanıtı
birlikte mevcut olduğunda tamamlanır. İş modeli/mimari gibi açıklama maddeleri
belge ve sunum kanıtıyla eşleştirilir; çalışan işlev gerektiren alt maddeler
yalnızca anlatımla kapatılmaz.

İki ana senaryo ve ödeme başarısızlığı/yeniden deneme, teklif reddi, yetkisiz
erişim, randevu çakışması ve yeniden kurulum ayrıca gösterilebilir olmalı.
Ödeme test ortamı gerçek para alındığı anlamına gelmez; test ortamının kabulü
teslim ölçütünde netleştirilmelidir. AI çıktıları gerçek analizden gelmeli;
çıktı uydurulmamalı ve nihai fiziksel kontrolün yerine geçirilmemelidir.

20 Kasım kontrolünde çekirdek akış, dış servis erişimleri veya paralel modüller
hedefin gerisindeyse ekip kapasitesi ve öğretim üyesiyle teslim beklentisi hemen
değerlendirilmeli. Zorunlu maddeler sessizce kapsam dışına çıkarılmamalıdır.

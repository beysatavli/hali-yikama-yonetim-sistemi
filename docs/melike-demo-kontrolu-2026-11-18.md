# Melike — panel entegrasyonu ve demo kontrolü

> **Onaylanan kapsam:** Bu 27 dosyalık düzeltme paketi, kullanıcının 18 Kasım 2026 tarihli açık onayıyla `melike` dalına tek commit olarak eklenir. PR #22 taslak kalır. SQL dosyası aynı içerikle taşınır; gerçek veritabanında SQL çalıştırılmaz. Test sonuçları aşağıda kendi ortam sınırlarıyla verilmiştir.

18 Kasım 2026. Takip: #49, #9 ve #35; frontend PR #22 taslak kalır. Başlangıç kaynak sürümü `melike/ad9a8990d999f97a56accd94ff37bacbd9bdb8ff`.

## Doğrulanan katkılar

| Commit | Çalışma |
| --- | --- |
| `71fca9e` | Merkezi admin demo arayüzleri; #20 |
| `b65bb82` | Firma paneli demo arayüzleri; #21 |
| `269611d` | Firma girişi ve React state ile oturum |
| `1949850` | Firma/admin entegrasyon çalışmaları, fiyat API'leri ve testleri |
| `ad9a899` | Firma girişinde ortak API yapılandırması; #48 |

Bu beş commit GitHub PR #22 commit listesinde doğrulandı. Eski commitlerin GitHub kullanıcı eşleştirmesi boş; yazar alanı Melike Nur Öz. Katkı kanıtı PR sahibi `melikenur13`, commitler ve Issue bağlantılarıdır. Commit geçmişi değiştirilmedi. `1949850` içindeki backend/SQL tabanı ekip çalışmalarına dayanır; tüm depo içeriği Melike'nin özgün geliştirmesi olarak sunulmaz.

## Bu düzeltmenin sonucu

- Siparişin gerçek durum kodu gösterilir. `PATCH /api/orders/{id}/status?new_status=...` sözleşmesi kullanılır; başarısız istek ekranda başarıya dönüşmez. 23 durum ve geçiş seçenekleri incelenen backend ile eşleştirildi. API'de doğrulanmayan tutar/ödeme alanlarına sıfır veya “ödenmedi” yazılmaz.
- Firma girişindeki mevcut ortak `API_URL` korunur; fiyat ve sipariş/istatistik çağrıları aynı `VITE_API_URL` değerini kullanır.
- Admin girişi yalnızca `admin` / `super_admin` kabul eder. Korumalı `/api/vendors/admin` bekleyen başvuruları da listeler. Onay/ret istekleri Bearer token gönderir. Liste ve değerlendirme uçları gerçek, aktif admin rolünü veritabanından tekrar doğrular. Müşteriye açık firma listesi yalnızca onaylı firmaları göstermeyi sürdürür.
- `/api/vendors/{vendor_id}/profile`, seçilen firmanın adı/telefonu/e-postası/açıklamasını mevcut yetki denetimi ve repository ile kaydeder. Başka firma değişmez. Zorunlu alana açıkça null/boş gönderilmesi 500 yerine 422 döndürür. Atlanan PATCH alanları korunur.
- Eski Firma Ayarları taslağı korunur; saat/kapasite taslağı kalıcı bilgilerden ayrı ve kaydedilmediği açıkça belirtilerek gösterilir.
- Demo SQL hazırlığı aynı içerikle `database/demo_pricing/prepare.sql` konumuna taşındı. Gamze'nin 37 numaralı taşıma adımıyla numara çakışması giderildi; gerçek veritabanında migration çalıştırılmadı.

## Test sonuçları

| Kaynak / kontrol | Sonuç | Sınır |
| --- | --- | --- |
| Canlı `melike/ad9a899` backend tabanı | Başarılı: 105 test | İzole SQLite |
| Düzeltme sonrası backend | Başarılı: 111 test | SQLite; gerçek kullanıcı veritabanı değil |
| Firma frontend | Başarılı: 24 test | Vitest/jsdom; mock API |
| Admin frontend | Başarılı: 4 test | Vitest/jsdom; mock API |
| İki panel build ve lint | Başarılı | TypeScript/Vite ve ESLint |
| `beyza/6d5d912` backend | 259 başarılı, 31 test atlandı | PostgreSQL sunucusu isteyen 31 test bu ortamda çalışmadı |
| `gamze/60839d3` SQL 01–44 | Kurulum başarılı: 39 tablo, 81 FK | Ayrı PGlite/PostgreSQL motoru; eşzamanlılık testi değil |
| Katalog seed'i ve manuel demo SQL'i | Tekrar çalıştırma başarılı | Özelleştirilmiş/pasif kayıt korundu; gerçek veri kullanılmadı |
| Gerçek tarayıcı + ortak demo PostgreSQL'i | Henüz test edilmedi | Demo için kritik |
| Android/iOS müşteri uygulaması | Henüz test edilmedi | Flutter SDK/cihaz doğrulaması yapılmadı |

Backend paketlerinde bir Starlette/httpx kullanımdan kaldırma uyarısı var; test hatası değil. Önceki ZIP'in 92 testlik tabanı ve oradaki derleme hatası canlı dalın sonucu olarak raporlanmadı.

## Özellik kabul tablosu

| Özellik | Durum | Demo için kalan |
| --- | --- | --- |
| Firma giriş / çıkış | API ve UI kontrolleri başarılı; kullanıcı daha önce yerel girişi doğruladı | Ortak sürümde tekrar prova; oturum React belleğinde, yenilemede giriş gerekir |
| Sipariş listeleme / durum | Sözleşme ve kalıcılık testleri başarılı | Güncel ortak backend durum/randevu akışıyla prova |
| Halı, leke, ek hizmet fiyatları | Mevcut CRUD ve aktiflik regresyonları başarılı | Ayrı demo PostgreSQL'i ve tarayıcıyla prova |
| Servis ücretleri | Alım/teslim/geri teslim ücretleri ve yetki testleri başarılı | #44 sözleşmesiyle uyumlandırma |
| Minimum sipariş tutarı | Kalıcı kayıt testi başarılı | #45'teki ekip kararı gereği bilgilendirme; otomatik ek ücret/engelleme değildir |
| Fiyat pasifleştirme/aktifleştirme ve silme | İzole testlerde başarılı | Gerçek kayıtlar silinmeden test verisiyle prova |
| Temel firma bilgileri | Yeni API/UI ve yeni DB oturumundan kalıcılık doğrulandı | Ortak demo ortamında prova |
| Saatler, kapasite, firma hesabı aktifliği | Henüz kalıcı API bağlantısı yok | Açık görev; eski taslak tamamlandı sayılmaz |
| Admin firma onay/ret | Token, aktif rol, bekleyen liste ve olumsuz senaryolar başarılı | Gerçek admin hesabıyla ortak demo provası |
| Diğer admin/operasyon/ödeme/rapor ekranları | Demo arayüzleri | Genel entegrasyon tamamlanmış sayılmaz |

## Ekip entegrasyonundaki açık noktalar

1. `develop` hâlâ `ecc7293`, `main` ilk commit üzerinde. Güncel çalışan ekip demosu `demo/0.1/f5caf08`; ayrı geliştirme zincirleri tümüyle birleşmiş değil. Bu çalışmada hiçbir PR merge edilmedi veya hedef dal değiştirilmedi.
2. #44, `City` / `District` modellerini `models/location.py` içinde tanımlar. Bu panel dalındaki eski fiyat kodu aynı modelleri `models/vendor_service_area.py` üzerinden içe aktarır. Birleştirmede tek model tanımı ve import sözleşmesi birlikte düzenlenmeli; yalnızca dosyaları üst üste kopyalamak yeterli değildir.
3. #44 hizmet bölgelerinde `PUT /api/vendor-service-areas/vendor/{vendor_id}/district/{district_id}` ve alan bazlı PATCH kullanır; paneldeki eski `vendor-pricing/.../areas` sözleşmesiyle adaptasyon/tek sözleşme kararı gerekir.
4. `melike` backend tabanı güncel `beyza` ve sonraki fotoğraf/QR/keşif/ön fiyat zincirinin tümünü içermez. Ekip kaynakları otomatik birleştirilmedi. Eski firma backend'inde personel rollerinin login yanıtına yansıtılması da güncel Beyza tabanıyla kontrol edilmeli.
5. #23'te yalnızca `api_service.dart`, sipariş formu, giriş ekranı ve widget testleri kaynak düzeyinde incelendi. `localhost:8000` cihaz adresi ve asenkron girişte ekran kapandıktan sonraki hata davranışı inceleme konusudur; mobil testler çalıştırılmış gibi raporlanmaz.

## Yeniden çalıştırma ve sunum provası

Backend: ayrı test ortamında `DATABASE_URL=sqlite://` ve test amaçlı `JWT_SECRET_KEY` ile `cd backend && python -m pytest -q`.

Her panel için `npm ci`, `npm test`, `npm run lint`, `npm run build`. API adresi: `VITE_API_URL=http://127.0.0.1:8000`; Vite değişkenleri build sırasında okunur. Admin ve firma için farklı geliştirme portları seçin.

Son prova ayrı demo veritabanıyla yapılmalı: admin girişi → bekleyen test başvurusunu onayla → firma girişi/firma seçimi → dört fiyat kategorisini oku/düzenle → fiyatı pasifleştir/aktifleştir → minimum tutar ve temel profil kaydet → yeniden yükleyip kalıcılığı göster → izinli sipariş aşamasını değiştir → başka firma hesabıyla erişimin reddini göster. Silme yalnızca bu prova için oluşturulmuş test fiyatında yapılmalı. Bu prova henüz tamamlanmış sayılmaz.

Kalan işler #49 / #9 / #35 üzerinde açık tutulur. #20 ve #21 arayüz kapsamıyla kapalı kalır; fiyat ve diğer gerçek veri bağlantıları onların tamamlanmasıyla karıştırılmaz.

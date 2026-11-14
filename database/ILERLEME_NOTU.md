# Çalışmaya devam notu — 8 Kasım 2026

## Kaldığımız yer

- Kullanıcı, pgAdmin'de `hali_yikama_yeni` veritabanında 01–35 adımlarını tamamladığını bildirdi.
- SQL dosyaları bu deponun `gamze` dalındaki `database/` klasöründe tutuluyor.
- Son dosya: [35_appointments.sql](35_appointments.sql).
- Kullanıcının bilgisayarına uzaktan bağlanılmadı; yerel veritabanının bütün dosyaları içerdiği bağımsız olarak doğrulanmadı.
- Devam ederken 01–35 ilk kurulum dosyalarını mevcut veritabanında yeniden çalıştırmayın veya tabloları silmeyin. Düzeltmeler yeni değişiklik dosyalarıyla uygulanmalı.

## Son adımlar

- 31: firma personeli.
- 32: firma içi personel görevleri ve fiziksel kontrol yetkisi.
- 33: firma araçları.
- 34: müsait alım/teslimat/geri getirme saat aralıkları.
- 35: sipariş randevuları, adres/saat/firma bağlantıları ve eşzamanlı kapasite kontrolü.

## Bir sonraki oturum

1. Yerel yedeğin alındığını ve 35. adımın hatasız tamamlandığını kontrol edin.
2. Sonraki konu: alım/teslimat görevlerinin personel ve araca atanması. 36 numarası bu not hazırlanırken henüz kullanılmadı.
3. Randevu/operasyon/kalite kontrol/teslimat akışı ile kalan gereksinimleri adım adım sürdürün.
4. Backend modelleri ile SQL şemasını Beyza ile ortaklaştırın.

## İnceleme bulguları unutulmamalı

01–34 kodları ayrı temiz PostgreSQL 16.2 test veritabanında birlikte kuruldu (36 tablo, 1 görünüm). 35 ayrıca test edildi. Bu, tüm uygulama gereksinimlerinin tamamlandığı anlamına gelmez.

Önceki incelemede şu düzeltme konuları belirlendi; henüz tamamı giderilmedi:

- Backend ile SQL tablo/alan/rol sözleşmesi farklı.
- Onay ve doğrulanmış ödeme olmadan yıkamaya geçiş için uçtan uca iş akışı koruması tamamlanmadı.
- Kabul sonrası sipariş kapsamı ve kanıt geçmişinin korunması eksik.
- Aynı kesin teklifin kalemlerinde tek fiziksel kontrol sürümü esas alınmalı.
- Leke ücretinin iki farklı yoldan tekrar yazılması önlenmeli.
- Erken ölçü/tarife alanlarının NaN kontrolleri ve teklif revizyon zinciri güçlendirilmeli.
- Hizmet koşulları/izin onayları, audit trail, komisyon/hakediş, yorum/şikâyet, bildirimler ve diğer kalan modüller henüz tamamlanmadı.

## Yerel yedek

GitHub SQL dosyalarını saklar; kullanıcının PostgreSQL verilerini otomatik yedeklemez.

pgAdmin: `hali_yikama_yeni` üzerine sağ tık → **Backup…** → **Format: Custom** → dosya adı `hali_yikama_35.backup` → **Backup**.

Bu yedek, diğer seçenekler varsayılanda bırakıldığında şemayı ve mevcut verileri içerir. Kişisel veri içerebileceğinden GitHub'daki public depoya yüklemek yerine kullanıcının kendi yedek alanında saklanmalıdır.

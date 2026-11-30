# Proje katkıları

YM 341 Yazılım Tasarımı ve Mimarisi dersi için ekip üyelerinin çalışma alanları ve GitHub kayıtları.

| Ekip üyesi | Çalışma alanı | GitHub kayıtları |
| --- | --- | --- |
| Beyza | Backend, API ve entegrasyon | [Sipariş, teklif ve lojistik API’leri](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/1) · [Birleşik demo](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/52) |
| Gamze | PostgreSQL şeması, SQL iş kuralları ve veritabanı doğrulaması | [Veritabanı tasarımı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/19) · [ER diyagramları](diagrams/er/) |
| Melike | Firma ve yönetici panelleri, panel API entegrasyonu | [Yönetim panelleri](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/22) · [Admin giriş ekranı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/60) |
| Selma | Flutter müşteri uygulaması ve proje dokümantasyonu | [Müşteri ekranları ve API bağlantısı](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/23) · [Proje README’si](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/56) |

## Gamze’nin teknik katkı notu

Gamze’nin proje README’sinde paylaştığı çalışma kaydı.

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

# hali-yikama-yonetim-sistemi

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
- SQL betiklerini çalıştırırken karşılaştığım transaction ve mevcut nesne hatalarını inceleyip veritabanı durumunu kontrol ederek kuruluma devam ettim.
- Çalışma dosyalarını `gamze` branch'indeki `database/` klasörüne ekledim; kendi hazırladığım modüllerin pgAdmin kurulum çıktılarını doğruladım.

### Ekip çalışması kapsamında katkı sağladığım bölümler

- Diğer ekip üyelerinin hazırladığı veritabanı tablolarını ve SQL dosyalarını proje gereksinimleri açısından gözden geçirme ve pgAdmin'de birlikte doğrulama çalışmalarına katkı sağladım.
- Müşteri, firma, sipariş, fiyatlandırma, ödeme, personel, araç, teslimat ve kalite kontrol verilerinin birbirine bağlandığı genel şemanın bütünlüğünün kontrol edilmesine destek verdim.
- Kurulum sırasında eksik kalan tabloların, ilişkilerin ve tetikleyicilerin tespit edilmesi ve uygulama akışına göre tamamlanması çalışmalarına katıldım.

Bu bölüm, bireysel olarak yürüttüğüm PostgreSQL/pgAdmin uygulama ve modül çalışmalarını ekipçe hazırlanan şemanın gözden geçirilmesi ve doğrulanmasına verdiğim katkılardan ayrı gösterir.

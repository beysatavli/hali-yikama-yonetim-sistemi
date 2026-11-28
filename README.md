# hali-yikama-yonetim-sistemi

## Veritabanı Mimarisi ve Bireysel Katkı Takibi

Uygulamanın veritabanı PostgreSQL üzerinde tasarlanmış, pgAdmin 4 ile yönetilmiş ve SQL dosyaları `database/` klasöründe konu sırasına göre tutulmuştur. Şema; kullanıcı ve adres yönetimi, firmalar ve hizmet alanları, halılar, sipariş ve randevu akışları, fiziksel kontrol ve revizyon, ödeme ve iade, teslimat ve bildirim, kalite kontrol, yorum ve bakım hatırlatmaları gibi uygulama süreçlerini kapsar. Tablolar arasındaki ilişkiler birincil ve yabancı anahtarlarla kurulmuş; veri doğrulama ve durum geçmişi gereken yerlerde kısıtlar ve tetikleyiciler kullanılmıştır.

### Gamze'nin bireysel çalışmaları

- Veritabanı gereksinimlerini proje dokümanındaki müşteri, firma ve platform yöneticisi süreçleriyle karşılaştırıp eksik veri ihtiyaçlarını belirledim.
- Siparişin baştan sona izlenmesi için tablo, durum geçmişi, doğrulama ve tetikleyici yapılarını pgAdmin 4'te uygulayıp sonuçlarını kontrol ettim. Hata veren SQL işlemlerinde transaction durumunu düzelterek kurulumu sürdürdüm.
- Sistem parametrelerini saklamak için `database/72_system_parameters.sql` dosyasını hazırladım.
- Bildirim gönderimlerinin ve teslimat durumlarının kaydı için `database/73_notification_deliveries.sql` dosyasını hazırladım; bildirim kayıtlarını koruyan ve güncelleyen kuralları pgAdmin 4'te uyguladım.
- Firma yorumları, puanları, fotoğrafları, firma yanıtları ve moderasyon geçmişi için `database/74_review_management.sql` dosyasını hazırladım.
- Halıların yeniden yıkama ve bakım zamanlarını izlemek için `database/75_carpet_maintenance_reminders.sql` dosyasını hazırladım.
- Hazırladığım bu SQL dosyalarını `gamze` branch'indeki `database/` klasörüne ekledim; kurulum çıktılarıyla tablo ve tetikleyici kontrollerini yaptım.

### Ortak katkı sağladığım çalışmalar

- Kullanıcı, firma, halı, sipariş, fiyatlandırma, ödeme, iade, personel, araç, teslimat ve kalite kontrol tablolarının uygulama gereksinimleriyle uyumunun gözden geçirilmesine katkı sağladım.
- Mevcut SQL kurulumlarını pgAdmin 4'te çalıştırma, çıkan sonuçları inceleme ve eksik ya da hatalı adımları belirleme çalışmalarına katıldım.
- Veritabanı nesnelerini kontrol ederek tabloların, görünümlerin ve ilgili tetikleyicilerin kurulum durumunu takip ettim.

Bireysel olarak hazırladığım modüller ile ekip çalışması kapsamında destek verdiğim veritabanı bölümleri yukarıda ayrı ayrı belirtilmiştir.

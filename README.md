# hali-yikama-yonetim-sistemi

## Veritabanı Mimarisi ve Bireysel Katkı Takibi

Projenin veritabanı PostgreSQL ile tasarlanmış ve pgAdmin 4 üzerinden yönetilmiştir. Veritabanı; müşteri, firma, halı, sipariş, ödeme, teslimat ve operasyon süreçlerini destekleyen ilişkili tablolardan oluşur. SQL dosyaları `database/` klasöründe numaralı ve konuya göre düzenlenmiştir.

### Gamze'nin çalışmaları

- Sistem parametreleri için `72_system_parameters.sql` dosyasını oluşturdum.
- Bildirim teslimat kayıtları için `73_notification_deliveries.sql` dosyasını oluşturdum ve ilgili tetikleyici kurallarını veritabanında uyguladım.
- Firma değerlendirme ve yorum süreçleri için `74_review_management.sql` dosyasını oluşturdum.
- Halı bakım ve yeniden yıkama hatırlatmaları için `75_carpet_maintenance_reminders.sql` dosyasını oluşturdum.
- Bu SQL dosyalarını pgAdmin 4 üzerinde çalıştırıp kurulum sonuçlarını kontrol ettim.
- Veritabanının diğer tablolarının ve süreçlerinin hazırlanmasına katkı sağladım.

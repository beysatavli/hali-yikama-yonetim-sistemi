# Demo fiyat hazırlığı

`prepare.sql`, önceki `37_demo_pricing.sql` dosyasının aynı içerikle taşınmış hâlidir. Gamze'nin `37_transport_tasks.sql` dosyasıyla numara çakışmaması için ilk kurulum sırasından ayrılmıştır.

Bu dosya uygulama başlarken otomatik çalışmaz. Mevcut veritabanında 01–44 ilk kurulum dosyalarını yeniden çalıştırmayın. Demo hazırlığı gerekiyorsa önce yedek alın ve eksik şemayı belirleyin; bu dosyayı ayrı test veritabanında değerlendirin. Bu değişiklik sırasında kullanıcının veritabanında SQL çalıştırılmadı.

01–44 tam şema üzerine iki kez uygulanması ve özelleştirilmiş/pasif katalog kaydını koruması ayrı PGlite ortamında doğrulandı. Bu kontrol gerçek PostgreSQL sunucusunda eşzamanlılık testi değildir.

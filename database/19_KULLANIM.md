# Paket 19 — Tek dosyada fotoğraf, AI, leke ve hasar tabloları

## pgAdmin'de çalıştırma

1. Bu klasördeki `19_photo_ai_stain_damage.sql` dosyasını açın.
2. GitHub dosya sayfasındaki **Download raw file** düğmesiyle indirin. Dosya uzantısı `.sql` olmalı.
3. pgAdmin'de **hali_yikama_yeni** veritabanına sağ tıklayıp **Query Tool** açın.
4. Üstteki klasör simgesiyle indirdiğiniz dosyayı açın.
5. Hiçbir bölümünü seçmeden **F5** ile dosyanın tamamını çalıştırın.

Ön koşul: 01–17 numaralı SQL dosyalarının başarıyla uygulanmış olması gerekir. Eksik temel tablo bulunursa paket hata verir; önceki tablolarınızı silmez veya yeniden kurmaz.

18_media_files.sql daha önce çalıştırılmadıysa paket aynı medya tablosunu oluşturur. Daha önce çalıştırıldıysa mevcut tablo ve kayıtları korunur. Bu paket çalıştıktan sonra 18. dosyayı ayrıca çalıştırmayın.

## Oluşan yapı

| Tablo | İçerik |
|---|---|
| media_files | Dosyanın depolama konumu, türü, boyutu ve yükleyen kullanıcı |
| carpet_stains | Müşteri leke beyanları ve firma kontrolündeki leke tespitleri |
| carpet_damages | Mevcut hasar/kondisyon tespitleri |
| carpet_photos | Sipariş halısının müşteri, kontrol, işlem öncesi/sonrası fotoğraf bağlantıları |
| ai_analyses | Ayrı saklanan AI tahminleri, model sürümü ve güven skorları |
| schema_migrations | SQL paketinin uygulanma bilgisi; teknik takip tablosu |

Sonuç bölümünde bu altı tablo görünür. Messages bölümünde **Paket 19 başarıyla kuruldu.** mesajı bulunur.

Aynı dosya tekrar çalıştırılırsa **Paket 19 zaten uygulanmış; tekrar çalıştırılmadı.** mesajı gösterilir ve kayıtlar değiştirilmez.

Hata çıkarsa devamındaki SQL kodlarını ayrı ayrı çalıştırmayın. Aynı Query Tool'da `ROLLBACK;` çalıştırıp hata mesajını inceleyin. Paket tek işlem içinde kurulur; hata halinde kısmi kurulum bırakmaz.

## İlişkiler ve veri kuralları

- Fotoğraflar, leke ve hasar kayıtları `order_items` üzerinden siparişteki tek fiziksel halıya bağlanır.
- Firma gözlemleri ayrıca doğru halının `carpet_inspections` kaydına bağlanır.
- Müşteri beyanını yalnızca siparişin müşterisi adına, firma gözlemini ilgili kontrol kaydının yazarı adına ekleyebilirsiniz.
- `other` leke türünde manuel leke adı zorunludur.
- Bir leke/hasara birden fazla fotoğraf eklenebilir. Bir fotoğraf kaydı en fazla bir leke veya hasarı işaret eder.
- İşaretli bölge verilirse x, y, width ve height sayısal değerleri 0–1 ölçeğinde fotoğraf sınırları içinde olmalıdır.
- AI fotoğrafı ve analiz aynı sipariş halısına ait olmalıdır. AI çıktısı müşteri beyanını veya fiziksel ölçümü değiştirmez.
- AI güven skorları 0–1 aralığındadır. Örneğin 0.93, %93'tür.
- Fotoğraf, leke, hasar ve AI kayıtlarında normal UPDATE/DELETE işlemleri engellenir; yeni tespitler yeni kayıt olarak eklenir.
- Dosyalar burada yüklenmez, görüntülenmez ve analiz edilmez; yalnızca bunlarla ilgili veritabanı kayıtları oluşturulur.

Bu paket, kontrolü yapan kişinin ilgili firmanın yetkili personeli olmasını henüz denetlemez. Firma personeli bağlantıları ve yetkilendirme kuralları ayrıca hazırlanacaktır. Müşteri onayı ve ödeme doğrulamasından önce yıkamayı engelleyen akış da teklif/ödeme tablolarıyla birlikte kurulacaktır.

## Doğrulama

PostgreSQL 16.2 üzerinde ayrı test veritabanlarında doğrulandı:

- 01–17 şeması üzerine, medya tablosu hem mevcutken hem eksikken kurulum.
- Tekrar çalıştırmada kayıtların korunması.
- Geçerli müşteri/firma tespitleri, fotoğraf bağlantıları ve başarılı/başarısız AI kayıtları.
- Yanlış kullanıcı/halı/kontrol bağlantısı, geçersiz fotoğraf bölgesi, yanlış dosya türü, geçersiz güven skoru ve geçmiş kayıtları değiştirme/silme dahil 28 geçersiz yazma girişiminin reddedilmesi.
- Eksik ön koşul veya çakışan tablo durumunda paketin tamamen geri alınması.

Bu kontroller kullanıcının bilgisayarındaki veritabanında değil, ayrı test ortamında çalıştırılmıştır.

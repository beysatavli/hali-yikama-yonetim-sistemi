# Müşteri uygulaması

Flutter müşteri uygulaması, demo dalında Selma'nın `85d844a` sürümünü esas alır.
Sipariş/randevu, kayıt, teklif kararı ve geri teslimat/teslimat saati ekranları
bu geliştirmeden gelir. Ortak demo kurulumu ve hesaplar için
[demo rehberine](../docs/demo.md) bakın.

Varsayılan backend adresi `http://localhost:8000`'dir. Demo başlatıcısı web
derlemesini `http://127.0.0.1:8010` adresine bağlar. Farklı bir backend için:

```bash
flutter run -d chrome --dart-define=API_BASE_URL=http://127.0.0.1:8010
```

Android emülatöründe bilgisayardaki API'ye bağlanmak için örneğin
`--dart-define=API_BASE_URL=http://10.0.2.2:8000` kullanın.

```bash
flutter analyze
flutter test --dart-define=API_BASE_URL=http://127.0.0.1:8010
flutter build web --release --no-web-resources-cdn --dart-define=API_BASE_URL=http://127.0.0.1:8010
```

Müşteri sipariş listesi ve detayı aşağı çekilerek yenilenir; detaydan geri
dönüldüğünde liste tekrar yüklenir. Firma demo panelinin otomatik yenilemesi
müşteri ekranlarını otomatik yenilemez.

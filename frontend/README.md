# Müşteri uygulaması

Yerel web demonstrasyonu için depo kökünden `python3 scripts/demo.py start`
komutunu çalıştırın. Uygulamayı ayrı çalıştırırken API adresini belirtebilirsiniz:

```sh
flutter pub get
flutter run --dart-define=API_BASE_URL=http://localhost:8000
```

Fiziksel telefonda API olarak cihazın erişebildiği bir HTTPS adresi kullanın.
Yerel demo başlatıcısı API'yi çalıştığı bilgisayarın loopback adresinde açar.
API adresini sonuna eğik çizgi eklemeden verin.

```sh
flutter analyze
flutter test
```

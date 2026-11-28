# Akıllı Halı Yıkama Hizmet Platformu

Halı yıkama hizmetini sipariş anından teslimata kadar tek bir sistemde yöneten platform.
Müşteri mobil uygulamadan firma bulur, sipariş ve randevu oluşturur, fiyat teklifini
onaylar ve halılarını takip eder. Firma, kurye ve yönetici işlemleri web panellerinden
yürütülür.

**YM 341 Yazılım Tasarımı ve Mimarisi** dersi projesi.

## Mimari

```mermaid
flowchart LR
    M["Müşteri uygulaması<br/>(Flutter)"] --> A
    F["Firma ve kurye paneli<br/>(React)"] --> A
    Y["Yönetici paneli<br/>(React)"] --> A
    A["REST API<br/>(FastAPI)"] --> D[("PostgreSQL")]
```

| Katman | Teknoloji |
| --- | --- |
| Mobil uygulama | Flutter, Dart |
| Web panelleri | React, TypeScript, Vite |
| Backend | Python, FastAPI, SQLAlchemy, JWT ile kimlik doğrulama |
| Veritabanı | PostgreSQL |

## Özellikler

### Müşteri uygulaması

- Kayıt, giriş, profil ve kayıtlı adres yönetimi
- Firma arama, filtreleme, öneriler, fiyat listesi ve yorumlar
- Dijital halı kartları, fotoğraf, leke ve hasar bildirimi
- Ön fiyat ile sipariş oluşturma ve tekrar sipariş verme
- Alım ve teslimat randevuları
- Kesin fiyat teklifini onaylama veya reddetme
- Bildirimler, teslimat QR kodu, değerlendirme ve şikâyet

### Firma ve kurye paneli

- Randevu, personel, araç ve kurye görevi yönetimi
- Tesise kabul, fiziksel kontrol ve kesin teklif hazırlama
- Yıkama, kurutma, kalite kontrol, paketleme ve teslimat adımları
- Finans kayıtları ve raporlar

### Yönetici paneli

- Firma başvurularını inceleme
- Kullanıcı, sipariş ve rapor ekranları
- Şikâyet, kampanya ve bildirim şablonu yönetimi

## Sipariş akışı

1. Müşteri firmayı, halıları, adresi ve alım saatini seçer; ön fiyatı görür.
2. Firma randevuyu onaylar ve kurye görevi atar.
3. Kurye halıları alır, firma fiziksel kontrol yapıp kesin teklif gönderir.
4. Müşteri teklifi **onaylarsa** halılar yıkanır, kontrol edilir ve QR kodu ile teslim edilir.
5. Müşteri teklifi **reddederse** halılar işlem görmeden geri teslim edilir.

> Ödeme ve fotoğraf analizi bu sürümde simüle edilir.

## Proje durumu

Geliştirme devam ediyor. Güncel ortak sürüm
[`integration/develop-sunum`](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/tree/integration/develop-sunum)
dalındadır; kurulum ve çalıştırma adımları kodla birlikte paylaşılacaktır.

## Ekip

| Kişi | GitHub | Sorumluluk |
| --- | --- | --- |
| Beyza | [@beysatavli](https://github.com/beysatavli) | Backend ve API, entegrasyon |
| Gamze | [@gamzematt](https://github.com/gamzematt) | Veritabanı tasarımı ve SQL |
| Melike | [@melikenur13](https://github.com/melikenur13) | Firma ve yönetici panelleri |
| Selma | [@selmaozc](https://github.com/selmaozc) | Müşteri mobil uygulaması |

# Halı yıkama veritabanı — ER diyagramları

Bu görseller, kullanıcının yüklediği `ER diyagramı.pgerd` dosyasındaki şema metadata'sından programatik olarak üretilmiştir. Gerçek veritabanı verisi içermez. Öğrencinin kendi hazırladığı yerleşimi ve tablo/ilişki adlarını kaynak olarak kullanır; yerleşim Graphviz ile yeniden düzenlenmiştir.

[Proje belge dizini](../../README.md)

## Açılacak dosyalar

| Dosya | İçerik |
| --- | --- |
| [Birleşik ER PDF](ER_Diyagramlari.pdf) | Genel görünümü ve yedi bölümü içeren 8 sayfalık çizim |
| Genel görünüm · [SVG](00_genel_er.svg) · [PNG](00_genel_er.png) | 36 tablo ve 74 yabancı anahtar |
| Tam şema · [PDF](08_tam_sema.pdf) · [SVG](08_tam_sema.svg) | Kaynak diyagramdaki bütün sütunlar ve ilişkiler |
| [Bölüm önizlemeleri](#bölüm-önizlemeleri) | Konu bazında PNG ve SVG görselleri |
| [İlişki listesi](iliski_listesi.csv) | Yabancı anahtar alanları ve kardinaliteler |
| [pgAdmin kaynak dosyası](kaynak_ER_diyagrami.pgerd) · [ZIP paketi](Hali_Yikama_ER_Diyagramlari.zip) | Düzenlenebilir kaynak ve çevrimdışı dosyalar |

## Çizgiler nasıl okunur?

- **PK:** birincil anahtar. **FK:** yabancı anahtar. **\*:** NOT NULL alan.
- Her çizgi bir FK kısıtıdır; çok sütunlu FK tek çizgi olarak çizilir.
- Çizgideki **F01…F74** kodu ilişki listesinde aynı FK'yi bulmanızı sağlar.
- Ana tablonun yanındaki **1**, bağlı kaydın bir ana kayda bağlanmasını ifade eder. FK nullable ise ana uç **0..1** olarak gösterilir.
- Bağlı tablonun yanındaki **0..N**, ana kayda sıfır veya birden fazla kayıt bağlanabilmesini ifade eder.
- Bağlı FK kolonları bir UNIQUE/PK anahtarı içeriyorsa bağlı uç **0..1** olur. Örneğin `quotes → quote_decisions` böyle çizilmiştir.
- Bir ebeveynin mutlaka bir çocuğu olmasını sağlayan ayrıca bir kural bulunmadığından, N tarafında alt sınır genellikle 0'dır.
- Gri kutular başka bölümlere referanstır; aynı tabloyu tekrar oluşturmuyoruz.
- Sadece PK ve UNIQUE kısıtları metadata'sı kullanılmıştır; koşullu benzersiz indeksler ve trigger/servis kuralları genel kardinaliteyi değiştirmiş gibi gösterilmemiştir.

## Kaynaktaki önemli eksik

Yüklenen dosyada **36 tablo ve 74 FK kısıtı** var. **`refunds` tablosu bu dosyada bulunmuyor.** Bu, yerel veritabanında da olmadığı anlamına gelmez; ERD daha önce oluşturulmuş veya tablo diyagrama alınmamış olabilir. pgAdmin'de `Tables` altında kontrol edilip varsa ERD'ye eklenerek yeniden kaydedilmelidir. Mevcut kaynakta bulunmayan tablo veya ilişki bu görsellere uydurularak eklenmemiştir.

`quote_totals` bir görünüm olduğundan kaynak ERD'deki tablo listesinde bulunmaması olağandır.

## Kontrol

36 tablo adı ve 74 FK'nin her yerel/uzak sütunu kaynak dosyaya karşı doğrulandı. Genel ve tam şema tüm bağlantıları içerir; bölümler ilgili alt kümeleri gösterir. Kardinalite, pgAdmin'deki bütün çizgilerin `onetomany` etiketi aynen kopyalanarak değil, kaynak UNIQUE/PK ve nullability bilgileriyle hesaplandı.

Bu dosyalar mevcut şemayı belgeler; önceki incelemede bulunan iş akışı/veri bütünlüğü eksiklerinin giderildiği anlamına gelmez. Diyagramın SQL ve backend ile son eşleştirmesi ekip tarafından kontrol edilmelidir.

## Yeniden üretim

Graphviz (`dot` komutu) ve Python `pypdf` paketi gerekir.

```bash
python generate_diagrams.py --source kaynak_ER_diyagrami.pgerd --output generated
```

## Bölüm önizlemeleri

### 01_kullanici_firma_personel

![01_kullanici_firma_personel](01_kullanici_firma_personel.png)

[Vektör SVG](01_kullanici_firma_personel.svg)

### 02_bolge_adres

![02_bolge_adres](02_bolge_adres.png)

[Vektör SVG](02_bolge_adres.svg)

### 03_hizmet_tarife

![03_hizmet_tarife](03_hizmet_tarife.png)

[Vektör SVG](03_hizmet_tarife.svg)

### 04_hali_siparis

![04_hali_siparis](04_hali_siparis.png)

[Vektör SVG](04_hali_siparis.svg)

### 05_kontrol_kanit_ai

![05_kontrol_kanit_ai](05_kontrol_kanit_ai.png)

[Vektör SVG](05_kontrol_kanit_ai.svg)

### 06_teklif_odeme

![06_teklif_odeme](06_teklif_odeme.png)

[Vektör SVG](06_teklif_odeme.svg)

### 07_arac_randevu

![07_arac_randevu](07_arac_randevu.png)

[Vektör SVG](07_arac_randevu.svg)

-- 01-35 kurulumundan sonra uygulanacak başlangıç verisi dosyasıdır.
-- Mevcut türlerin adını, açıklamasını veya aktiflik durumunu değiştirmez.
BEGIN;

LOCK TABLE public.carpet_types IN SHARE ROW EXCLUSIVE MODE;

CREATE TEMP TABLE seed_carpet_types_36 (
    code VARCHAR(50) PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT
) ON COMMIT DROP;

-- Tek seçimli katalog için başlangıç hizmet sınıflarıdır.
-- Malzeme ve dokuma özelliklerinin tamamını modelleyen bir taksonomi değildir.
INSERT INTO seed_carpet_types_36 (code, name, description)
VALUES
    ('wool', 'Yün',
     'Ana hizmet sınıfı yün olarak belirlenen halılar.'),
    ('shaggy', 'Shaggy',
     'Uzun havlı, shaggy olarak sınıflandırılan halılar.'),
    ('handwoven', 'El Dokuması',
     'Ana hizmet sınıfı el dokuması olarak belirlenen halılar.'),
    ('machine_woven', 'Makine Dokuması',
     'Standart makine dokuması hizmet sınıfındaki halılar.'),
    ('silk', 'İpek',
     'Ana hizmet sınıfı ipek olarak belirlenen hassas halılar.'),
    ('kilim', 'Kilim',
     'Kilim olarak sınıflandırılan düz dokuma ürünler.'),
    ('other', 'Diğer / Bilinmiyor',
     'Türü bilinmeyen veya mevcut sınıflara uymayan halılar; tesiste doğrulanır.');

-- Aynı ad farklı kodla önceden eklenmişse sessizce eksik seed bırakma.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM seed_carpet_types_36 s
        JOIN public.carpet_types t ON LOWER(t.name) = LOWER(s.name)
        WHERE t.code <> s.code
          AND NOT EXISTS (
              SELECT 1 FROM public.carpet_types existing
              WHERE existing.code = s.code
          )
    ) THEN
        RAISE EXCEPTION
            'Bir halı türü adı farklı kodla zaten mevcut. Kod eşleştirmesini inceleyip dosyayı yeniden çalıştırın.';
    END IF;
END;
$$;

INSERT INTO public.carpet_types (code, name, description, is_active)
SELECT code, name, description, TRUE
FROM seed_carpet_types_36
ON CONFLICT (code) DO NOTHING;

COMMIT;

SELECT id, code, name, is_active
FROM public.carpet_types
WHERE code IN (
    'wool', 'shaggy', 'handwoven', 'machine_woven',
    'silk', 'kilim', 'other'
)
ORDER BY name;

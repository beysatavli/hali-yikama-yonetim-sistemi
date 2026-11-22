# Backend ve API

`beyza` dalındaki backend, [Gamze'nin SQL 01–60 şemasını](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/19)
kullanır. Uygulama içi sipariş bildirimlerini yazan SQL 61 kaynağı `backend/sql`
dizinindedir. Ortak sürümde SQL 01–60 kökteki `database/` dizininde bulunabilir.

Bu dalda PostgreSQL testini çalıştırmak için SQL kaynağını ayrı bir geçici
dizine çıkarın. Aşağıdaki yama, sabitlenen kaynak commit'inde SQL 51 kurulumunu
durduran fazla virgülü çıkarır.

```bash
# Depo kökünden çalıştırın.
repo_dir=$(pwd)
schema_copy=$(mktemp -d)
git fetch origin gamze
git archive 9fac697915dc9946d213cc0f86f9efad0de0c536 database | tar -x -C "$schema_copy"
git -C "$schema_copy" apply --unidiff-zero "$repo_dir/backend/sql/gamze_51_payout_syntax.patch"
export BACKEND_SQL_DIR="$schema_copy/database"
```

`backend/.env.example` dosyasındaki API ayarlarını yerel ortama uygulayın.
`TEST_POSTGRES_ADMIN_URL` için veritabanı oluşturma yetkisi olan ayrı bir
yerel PostgreSQL test sunucusu kullanın. Testler kendi geçici veritabanlarını
kurup kaldırır.

```bash
cd backend
python -m pytest -q
uvicorn app.main:app --reload
```

OpenAPI sözleşmesi `/docs` adresindedir. Müşteri teslim onayı normal siparişi
`delivered`, ret sonrası geri teslimi `returned` durumuna taşır. Komisyon ve
hakediş API uçları yöneticiye okuma erişimi sağlar.

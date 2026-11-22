# Backend ve API

`beyza` dalındaki backend, Gamze'nin kalite ve teslim kanıtı tablolarını içeren
SQL 01–62 şemasını kullanır. `backend/sql/order_customer_notifications.sql`
uygulama içi sipariş bildirimleri için bu şemanın ardından çalışır. Ortak sürümde
SQL 01–62 kökteki
`database/` dizininde bulunabilir. [SQL PR #19](https://github.com/beysatavli/hali-yikama-yonetim-sistemi/pull/19)

Bu dalda PostgreSQL testini çalıştırmak için SQL kaynağını ayrı bir geçici
dizine çıkarın. Aşağıdaki yama, sabitlenen kaynak commit'inde SQL 51 kurulumunu
durduran fazla virgülü çıkarır.

```bash
# Depo kökünden çalıştırın.
repo_dir=$(pwd)
schema_copy=$(mktemp -d)
git fetch origin gamze
git archive 4f2bfcad8f2497e31ce40a97cc01ae9f6ed9d4fd database | tar -x -C "$schema_copy"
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

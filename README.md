# Smartup ERP → PostgreSQL ETL (Airflow)

Smartup ERP (`https://smartup.online`) REST API'sidan ma'lumotlarni olib,
tozalab (ETL), PostgreSQL'ga yuklaydigan, Apache Airflow orqali kunlik
avtomatik yangilanishga mo'ljallangan pipeline.

Yakuniy `mart` jadvallari — Power BI uchun ma'lumot manbai.

---

## Tezkor boshlash

```bash
# 1. Repo'ni clone qiling
git clone <repo> && cd smartup

# 2. .env yarating (.env.example'dan nusxa olib)
cp .env.example .env
# Tahrirlang: SMARTUP_USERNAME, SMARTUP_PASSWORD, TARGET_DB_URL, ...

# 3. Target Postgres'da sxema yarating
psql "$TARGET_DB_URL" -f sql/ddl.sql

# 4. Lokal sinov (Docker'siz, faqat extract+transform):
pip install -r requirements.txt
python -m dags.smartup.probe inventory

```

---

## Arxitektura

```
Smartup API  ──┐
               │  client.py (retry, rate-limit, date-chunk)
               ▼
          raw.<endpoint>        ← JSONB land (diagnostika)
               │  transform.py (flatten, dates, dedup, nested split)
               ▼
          mart.<table>          ← Power BI shu yerdan o'qiydi
```

**Ikki DAG:**
- `smartup_reference_dag` — kunda 02:00, full reload (TRUNCATE + INSERT)
- `smartup_transactional_dag` — kunda 03:00, incremental + backfill
  (DELETE oyna + INSERT, idempotent)

---

## Loyiha strukturasi

```
smartup/
├── Dockerfile
├── .env.example
├── requirements.txt
├── sql/ddl.sql                  # raw + mart sxema
├── dags/
│   ├── smartup_reference_dag.py
│   ├── smartup_transactional_dag.py
│   └── smartup/
│       ├── config.py            # endpoint registry
│       ├── auth.py              # Basic + headers
│       ├── client.py            # extract (retry, chunk)
│       ├── transform.py         # tozalash (pure funcs)
│       ├── load.py              # upsert / truncate-insert / delete-window
│       ├── probe.py             # jonli API probe
│       └── utils.py
└── tests/
    └── test_transform.py
```

---

## Endpoint registry

[`dags/smartup/config.py`](dags/smartup/config.py) — barcha endpointlar
config-driven holda saqlanadi. 3 tur:

| kind             | misol           | strategiya                          |
|------------------|-----------------|-------------------------------------|
| `reference`      | products, contracts | kunlik full reload (TRUNCATE+INSERT) |
| `nested_split`   | product_price   | ota + bola jadvalga ajratish        |
| `transactional`  | orders, visit   | sana oynasi, idempotent             |

---

## Mart jadval sxemalari

Quyidagi 5 ta jadval **qat'iy sxema** bilan (5-bo'lim — spec):

- `mart.products` (18 ta ustun, PK=`product_id`)
- `mart.inventory_prices` (PK=`inventory_code`)
- `mart.inventory_price_detail` (PK=`inventory_code, price_type_code, card_code`)
- `mart.orders` (51 ta ustun, PK=`deal_id`, incremental=`deal_time`)
- `mart.contracts` (14 ta ustun, PK=`contract_id`)

To'liq DDL: [`sql/ddl.sql`](sql/ddl.sql).

Qolgan endpointlar uchun sxema probe natijalaridan keyin qo'shiladi.

---

## Joriy holat

**Tayyor:**
- Endpoint registry, autentifikatsiya va extract client (retry, sana bo'yicha bo'laklash)
- `transform.py`, `load.py`, `sql/ddl.sql` va ikki DAG
- `transform` uchun smoke testlar (`pytest`, 5 ta test)

**Sinovda:**
- DAG'lar lokal Docker'dagi Airflow'da ishga tushirilgan, lekin barqaror ishlashi hali ta'minlanmagan

**Qolgan ishlar:**
- `docker-compose.yaml`ni repo'ga qo'shish
- Qolgan endpointlarni qo'shish va ularning sxemasini shu yerga yozish
- Xatolarni tuzatib, kunlik yangilanishni barqaror qilish

---

## Xavfsizlik

- Secret'lar (`SMARTUP_PASSWORD`, `TARGET_DB_URL`, ...) **faqat** `.env` yoki
  Airflow Connections'da. Kodga hech qachon yozilmaydi.
- `.env` `.gitignore`'da.
- Airflow Connection nomi: `smartup_postgres` (target warehouse uchun).

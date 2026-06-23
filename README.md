# Smartup ERP → PostgreSQL ETL (Airflow)

Smartup ERP (`https://smartup.online`) REST API'sidan ma'lumotlarni olib,
tozalab (ETL), PostgreSQL'ga yuklaydigan, Apache Airflow orqali kunlik
avtomatik yangilanadigan pipeline.

Yakuniy `mart` jadvallari — Power BI uchun ma'lumot manbai.

> Bu README **bosqichma-bosqich** to'ldirilmoqda. Hozirgi holat: 1-bosqich
> (skeleton) tugadi, 2-3-bosqich (registry + extract client) tayyor,
> 4-bosqich (jonli API probe) keyingi qadam.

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

# 5. Airflow'ni ko'tarish (8-bosqichda qo'shiladi)
# docker compose up -d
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
├── docker-compose.yaml          # (8-bosqichda)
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
│       ├── probe.py             # jonli API probe (4-bosqich)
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

Qolgan endpointlar uchun sxema **probe**'dan keyin shu yerga qo'shiladi.

---

## Bosqichlar (joriy holat)

- [x] **1.** Loyiha skeleti, `.env.example`, `requirements.txt`, `Dockerfile`
- [x] **2.** `config.py` — endpoint registry
- [x] **3.** `auth.py` + `client.py` (retry/chunk)
- [ ] **4.** Jonli API probe — `response_key`, date-filter nomlarini aniqlash
- [ ] **5.** Excel namunalari bilan transform testlar
- [ ] **6.** `ddl.sql` + 5 ta mart jadvalni end-to-end yurgizish
- [ ] **7.** Qolgan endpointlarni qo'shish
- [ ] **8.** `docker-compose.yaml` + 2 DAG Airflow'da
- [ ] **9.** README to'ldirish (har jadval sxemasi)

---

## Xavfsizlik

- Secret'lar (`SMARTUP_PASSWORD`, `TARGET_DB_URL`, ...) **faqat** `.env` yoki
  Airflow Connections'da. Kodga hech qachon yozilmaydi.
- `.env` `.gitignore`'da.
- Airflow Connection nomi: `smartup_postgres` (target warehouse uchun).

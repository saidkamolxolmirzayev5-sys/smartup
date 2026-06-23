-- ============================================================================
-- Smartup ETL DDL — idempotent (CREATE ... IF NOT EXISTS).
-- 2 layered sxema:
--   raw  — xom JSON land (diagnostika, reprocess)
--   mart — tozalangan, tiplangan, Power BI uchun
-- ============================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS mart;

-- ---------------------------------------------------------------------------
-- RAW layer — har endpoint uchun JSONB land jadval
-- ---------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS raw.products            (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.contracts           (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.product_price       (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.price_type          (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.service             (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.product_group       (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.producer            (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.legal_person        (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.natural_person      (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.person_group        (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.room                (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.return_reason       (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.balance             (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.equipment_balance   (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());

CREATE TABLE IF NOT EXISTS raw.orders              (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.visit               (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.cashin              (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.deal_return         (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.fm_movement         (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.kw_movement         (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.stocktaking         (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.writeoff            (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.kw_return           (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.input               (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.purchase            (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.bank_operation      (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());
CREATE TABLE IF NOT EXISTS raw.equipment_movement  (id BIGSERIAL PRIMARY KEY, payload JSONB, _extracted_at TIMESTAMP DEFAULT NOW());

-- ---------------------------------------------------------------------------
-- MART layer — 5 qat'iy sxemali jadval (5-bo'lim)
-- ---------------------------------------------------------------------------

-- 5.1 products
CREATE TABLE IF NOT EXISTS mart.products (
    product_id           TEXT PRIMARY KEY,
    code                 TEXT,
    name                 TEXT,
    short_name           TEXT,
    weight_netto         NUMERIC,
    weight_brutto        NUMERIC,
    litr                 NUMERIC,
    box_type_code        TEXT,
    box_quant            NUMERIC,
    producer_code        TEXT,
    measure_code         TEXT,
    order_no             INTEGER,
    article_code         TEXT,
    barcodes             TEXT,
    gtin                 TEXT,
    ikpu                 TEXT,
    tnved                TEXT,
    marking_group_code   TEXT
);

-- 5.2 inventory_prices (parent)
CREATE TABLE IF NOT EXISTS mart.inventory_prices (
    inventory_code     TEXT PRIMARY KEY,
    inventory_barcode  TEXT
);

-- 5.3 inventory_price_detail (child)
CREATE TABLE IF NOT EXISTS mart.inventory_price_detail (
    inventory_code   TEXT,
    price_type_code  TEXT,
    card_code        TEXT,
    price            NUMERIC,
    PRIMARY KEY (inventory_code, price_type_code, card_code)
);

-- 5.4 orders (logistics)
CREATE TABLE IF NOT EXISTS mart.orders (
    filial_code                TEXT,
    external_id                TEXT,
    deal_id                    TEXT PRIMARY KEY,
    invoice_external_id        TEXT,
    subfilial_code             TEXT,
    deal_time                  TIMESTAMP,
    delivery_number            TEXT,
    delivery_date              DATE,
    booked_date                DATE,
    total_amount               NUMERIC,
    room_id                    TEXT,
    room_code                  TEXT,
    room_name                  TEXT,
    robot_code                 TEXT,
    lap_code                   TEXT,
    sales_manager_id           TEXT,
    sales_manager_code         TEXT,
    sales_manager_name         TEXT,
    expeditor_id               TEXT,
    expeditor_code             TEXT,
    expeditor_name             TEXT,
    person_id                  TEXT,
    person_code                TEXT,
    person_name                TEXT,
    person_local_code          TEXT,
    person_latitude            NUMERIC,
    person_longitude           NUMERIC,
    person_tin                 TEXT,
    currency_code              TEXT,
    owner_person_code          TEXT,
    manager_code               TEXT,
    van_code                   TEXT,
    contract_code              TEXT,
    contract_number            TEXT,
    invoice_number             TEXT,
    payment_type_code          TEXT,
    deal_margin_kind           TEXT,
    deal_margin_value          NUMERIC,
    visit_payment_type_code    TEXT,
    note                       TEXT,
    deal_note                  TEXT,
    status                     TEXT,
    with_marking               BOOLEAN,
    self_shipment              BOOLEAN,
    delivery_address_short     TEXT,
    delivery_address_full      TEXT,
    marking_attaching_method   TEXT,
    visit_id                   TEXT,
    total_weight_netto         NUMERIC,
    total_weight_brutto        NUMERIC,
    total_litre                NUMERIC
);
CREATE INDEX IF NOT EXISTS ix_orders_deal_time ON mart.orders (deal_time);

-- 5.5 contracts
CREATE TABLE IF NOT EXISTS mart.contracts (
    contract_id            TEXT PRIMARY KEY,
    filial_code            TEXT,
    code                   TEXT,
    contract_date          DATE,
    contract_number        TEXT,
    name                   TEXT,
    person_code            TEXT,
    currency_code          TEXT,
    expiry_date            DATE,
    note                   TEXT,
    initial_amount         NUMERIC,
    initial_expiry_date    DATE,
    state                  TEXT,
    is_main                BOOLEAN
);

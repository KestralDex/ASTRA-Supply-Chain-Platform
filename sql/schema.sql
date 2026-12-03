-- ============================================================================
-- ASTRA Canonical PostgreSQL + PostGIS DDL Schema
-- Supply Chain Resilience Intelligence Platform
-- Version: 1.0 (Milestone 2 Foundation)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "postgis";

-- ----------------------------------------------------------------------------
-- 1. Supply Chain Nodes (Facilities, Ports, Suppliers, DCs, Markets)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS supply_chain_nodes (
    node_id VARCHAR(64) PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    node_type VARCHAR(32) NOT NULL CHECK (node_type IN (
        'SUPPLIER', 'MANUFACTURING_PLANT', 'PORT', 'AIRPORT',
        'DISTRIBUTION_CENTER', 'CUSTOMER_MARKET'
    )),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90.0 AND 90.0),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180.0 AND 180.0),
    geom GEOMETRY(Point, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)
    ) STORED,
    country VARCHAR(100) NOT NULL,
    city VARCHAR(100) NOT NULL,
    region VARCHAR(100) NOT NULL,
    capacity_per_day DOUBLE PRECISION DEFAULT 1000.0 CHECK (capacity_per_day >= 0),
    current_dwell_days DOUBLE PRECISION DEFAULT 0.0 CHECK (current_dwell_days >= 0),
    operating_status VARCHAR(32) DEFAULT 'OPERATIONAL' CHECK (operating_status IN (
        'OPERATIONAL', 'CONGESTED', 'DISRUPTED', 'CLOSED'
    )),
    data_source VARCHAR(32) DEFAULT 'SYNTHETIC_DEMO' CHECK (data_source IN (
        'VERIFIED_EXTERNAL', 'USER_IMPORTED', 'SYNTHETIC_DEMO'
    )),
    attributes JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_nodes_geom ON supply_chain_nodes USING GIST(geom);
CREATE INDEX IF NOT EXISTS idx_nodes_type ON supply_chain_nodes(node_type);
CREATE INDEX IF NOT EXISTS idx_nodes_region ON supply_chain_nodes(region);

-- ----------------------------------------------------------------------------
-- 2. Multi-Modal Transport Lanes
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS transport_lanes (
    lane_id VARCHAR(64) PRIMARY KEY,
    origin_node_id VARCHAR(64) NOT NULL REFERENCES supply_chain_nodes(node_id) ON DELETE RESTRICT,
    destination_node_id VARCHAR(64) NOT NULL REFERENCES supply_chain_nodes(node_id) ON DELETE RESTRICT,
    mode VARCHAR(32) NOT NULL CHECK (mode IN ('ROAD', 'OCEAN', 'AIR', 'RAIL', 'MULTIMODAL')),
    transit_time_days DOUBLE PRECISION NOT NULL CHECK (transit_time_days > 0),
    cost_per_unit_usd DOUBLE PRECISION NOT NULL CHECK (cost_per_unit_usd >= 0),
    carbon_kg_per_unit DOUBLE PRECISION NOT NULL CHECK (carbon_kg_per_unit >= 0),
    capacity_units_per_day DOUBLE PRECISION DEFAULT 5000.0 CHECK (capacity_units_per_day >= 0),
    distance_km DOUBLE PRECISION NOT NULL CHECK (distance_km >= 0),
    is_active BOOLEAN DEFAULT TRUE NOT NULL,
    congestion_factor DOUBLE PRECISION DEFAULT 1.0 CHECK (congestion_factor >= 1.0),
    corridor_geom GEOMETRY(LineString, 4326),
    data_source VARCHAR(32) DEFAULT 'SYNTHETIC_DEMO' CHECK (data_source IN (
        'VERIFIED_EXTERNAL', 'USER_IMPORTED', 'SYNTHETIC_DEMO'
    )),
    attributes JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    CONSTRAINT chk_lane_no_self_loop CHECK (origin_node_id <> destination_node_id)
);

CREATE INDEX IF NOT EXISTS idx_lanes_origin ON transport_lanes(origin_node_id);
CREATE INDEX IF NOT EXISTS idx_lanes_dest ON transport_lanes(destination_node_id);
CREATE INDEX IF NOT EXISTS idx_lanes_geom ON transport_lanes USING GIST(corridor_geom);

-- ----------------------------------------------------------------------------
-- 3. Disruption Events (Weather, Labor, Port, Canal, Geopolitical)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS disruption_events (
    event_id VARCHAR(64) PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    category VARCHAR(32) NOT NULL CHECK (category IN (
        'WEATHER', 'LABOR_STRIKE', 'PORT_CONGESTION', 'CANAL_BOTTLENECK', 'GEOPOLITICAL'
    )),
    severity VARCHAR(32) NOT NULL CHECK (severity IN (
        'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'
    )),
    center_latitude DOUBLE PRECISION,
    center_longitude DOUBLE PRECISION,
    radius_km DOUBLE PRECISION,
    geofence_geom GEOMETRY(Geometry, 4326),
    estimated_duration_hours DOUBLE PRECISION CHECK (estimated_duration_hours >= 0),
    impact_start TIMESTAMPTZ NOT NULL,
    impact_end TIMESTAMPTZ,
    status VARCHAR(32) DEFAULT 'ACTIVE' CHECK (status IN (
        'ACTIVE', 'MONITORING', 'RESOLVED', 'EXPIRED'
    )),
    data_source VARCHAR(32) DEFAULT 'SYNTHETIC_DEMO' CHECK (data_source IN (
        'VERIFIED_EXTERNAL', 'USER_IMPORTED', 'SYNTHETIC_DEMO'
    )),
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_disruptions_geofence ON disruption_events USING GIST(geofence_geom);
CREATE INDEX IF NOT EXISTS idx_disruptions_status ON disruption_events(status);

-- ----------------------------------------------------------------------------
-- 4. Active Shipments
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS active_shipments (
    shipment_id VARCHAR(64) PRIMARY KEY,
    order_id VARCHAR(64) NOT NULL,
    origin_node_id VARCHAR(64) NOT NULL REFERENCES supply_chain_nodes(node_id),
    destination_node_id VARCHAR(64) NOT NULL REFERENCES supply_chain_nodes(node_id),
    current_node_id VARCHAR(64) NOT NULL REFERENCES supply_chain_nodes(node_id),
    active_lane_id VARCHAR(64) REFERENCES transport_lanes(lane_id),
    item_category VARCHAR(100) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total_value_usd DOUBLE PRECISION NOT NULL CHECK (total_value_usd >= 0),
    scheduled_days INTEGER NOT NULL CHECK (scheduled_days >= 0),
    predicted_delay_prob DOUBLE PRECISION DEFAULT 0.0 CHECK (predicted_delay_prob BETWEEN 0.0 AND 1.0),
    status VARCHAR(32) DEFAULT 'IN_TRANSIT' CHECK (status IN (
        'IN_TRANSIT', 'DELAYED', 'REROUTED', 'DELIVERED', 'HELD'
    )),
    data_source VARCHAR(32) DEFAULT 'SYNTHETIC_DEMO' CHECK (data_source IN (
        'VERIFIED_EXTERNAL', 'USER_IMPORTED', 'SYNTHETIC_DEMO'
    )),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_shipments_current_node ON active_shipments(current_node_id);
CREATE INDEX IF NOT EXISTS idx_shipments_active_lane ON active_shipments(active_lane_id);

-- ----------------------------------------------------------------------------
-- 5. Human-in-the-Loop Governance & Audit Ledger
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS governance_review_ledger (
    tx_id VARCHAR(64) PRIMARY KEY,
    scenario_id VARCHAR(64) NOT NULL,
    disruption_id VARCHAR(64) REFERENCES disruption_events(event_id),
    reviewer_user_id VARCHAR(64) NOT NULL,
    reviewer_role VARCHAR(64) NOT NULL,
    decision VARCHAR(32) NOT NULL CHECK (decision IN (
        'STAGED', 'APPROVED_BY_HUMAN', 'MODIFIED', 'REJECTED'
    )),
    -- STRICT SAFETY INVARIANT: ASTRA never executes autonomous ERP/TMS operations.
    execution_performed BOOLEAN DEFAULT FALSE NOT NULL CHECK (execution_performed = FALSE),
    override_rationale TEXT,
    staged_recommendation JSONB NOT NULL,
    cryptographic_sha256 VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_governance_reviewer ON governance_review_ledger(reviewer_user_id);
CREATE INDEX IF NOT EXISTS idx_governance_tx ON governance_review_ledger(tx_id);

-- ----------------------------------------------------------------------------
-- 6. Tenant-Isolated Merchant Datasets & Records (Data Explorer)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS merchant_datasets (
    tenant_id VARCHAR(128) NOT NULL,
    dataset_id VARCHAR(128) NOT NULL,
    title VARCHAR(255) NOT NULL,
    description TEXT,
    entity_type VARCHAR(64) NOT NULL DEFAULT 'other' CHECK (entity_type IN (
        'orders', 'products', 'suppliers', 'inventory',
        'purchase_orders', 'shipments', 'facilities', 'other'
    )),
    origin VARCHAR(32) NOT NULL DEFAULT 'MERCHANT' CHECK (origin IN (
        'MERCHANT', 'EXTERNAL', 'DEMONSTRATION', 'UNCLASSIFIED'
    )),
    source VARCHAR(255) NOT NULL,
    source_url TEXT,
    licence VARCHAR(128) DEFAULT 'MERCHANT_OWNED',
    verification_status VARCHAR(32) DEFAULT 'VERIFIED' CHECK (verification_status IN (
        'VERIFIED', 'DERIVED', 'ESTIMATED', 'SYNTHETIC', 'UNAVAILABLE'
    )),
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    date_column VARCHAR(128),
    date_min DATE,
    date_max DATE,
    record_count INTEGER NOT NULL DEFAULT 0 CHECK (record_count >= 0),
    duplicate_rows INTEGER NOT NULL DEFAULT 0 CHECK (duplicate_rows >= 0),
    completeness_pct DOUBLE PRECISION,
    columns_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    hidden_sensitive_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    raw_file_path TEXT,
    PRIMARY KEY (tenant_id, dataset_id)
);

CREATE TABLE IF NOT EXISTS merchant_records (
    id BIGSERIAL PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    dataset_id VARCHAR(128) NOT NULL,
    record_id VARCHAR(128) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    row_index INTEGER NOT NULL,
    observed_at TEXT,
    data_json JSONB NOT NULL,
    source VARCHAR(255) NOT NULL,
    source_url TEXT,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    licence VARCHAR(128) DEFAULT 'MERCHANT_OWNED',
    verification_status VARCHAR(32) DEFAULT 'VERIFIED',
    FOREIGN KEY (tenant_id, dataset_id)
        REFERENCES merchant_datasets(tenant_id, dataset_id) ON DELETE CASCADE,
    UNIQUE (tenant_id, dataset_id, content_hash)
);

CREATE INDEX IF NOT EXISTS idx_merchant_records_tenant_ds
    ON merchant_records(tenant_id, dataset_id);

-- ----------------------------------------------------------------------------
-- 7. Ingestion Sync Logs & External Market Cache (Market Discovery)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS ingestion_sync_logs (
    sync_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(128) NOT NULL,
    dataset_id VARCHAR(128) NOT NULL,
    source VARCHAR(255) NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('SUCCESS', 'PARTIAL', 'FAILED')),
    rows_received INTEGER NOT NULL DEFAULT 0,
    rows_inserted INTEGER NOT NULL DEFAULT 0,
    rows_deduplicated INTEGER NOT NULL DEFAULT 0,
    rows_rejected INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    error_detail TEXT
);

CREATE INDEX IF NOT EXISTS idx_sync_logs_tenant ON ingestion_sync_logs(tenant_id, started_at DESC);

CREATE TABLE IF NOT EXISTS external_market_records (
    id BIGSERIAL PRIMARY KEY,
    provider VARCHAR(64) NOT NULL,
    record_id VARCHAR(128) NOT NULL,
    content_hash VARCHAR(64) NOT NULL,
    category VARCHAR(64) NOT NULL,
    country_code VARCHAR(16),
    observed_at TEXT,
    payload_json JSONB NOT NULL,
    source_url TEXT NOT NULL,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    licence VARCHAR(128) NOT NULL,
    verification_status VARCHAR(32) NOT NULL DEFAULT 'VERIFIED',
    UNIQUE (provider, record_id, content_hash)
);

CREATE TABLE IF NOT EXISTS api_response_cache (
    cache_key VARCHAR(255) PRIMARY KEY,
    provider VARCHAR(64) NOT NULL,
    source_url TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL
);

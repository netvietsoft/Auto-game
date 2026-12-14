-- ============================================================================
-- DATABASE SCHEMA: Auto Clicker - Automatic Tap (100% Equivalent Blueprint)
-- Database Engine: PostgreSQL / MySQL / SQLite / Room Database
-- ============================================================================

-- 1. Table: configurations (Stores Multi-Mode Scripts/Profiles)
CREATE TABLE IF NOT EXISTS configurations (
    id INTEGER PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    stop_condition_checked INTEGER NOT NULL DEFAULT 0, -- 0: Run indefinitely, 1: Amount of time, 2: Number of cycles
    time_value INTEGER NOT NULL DEFAULT 300,            -- Time value in seconds for timer mode
    number_of_cycles INTEGER NOT NULL DEFAULT 10,       -- Cycle count for loop mode
    anti_detection BOOLEAN NOT NULL DEFAULT FALSE,      -- Randomize coordinates to prevent bot detection
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Table: targets (Stores Individual Tap Points & Swipe Gestures per Configuration)
CREATE TABLE IF NOT EXISTS targets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    configuration_id INTEGER NOT NULL,
    target_order INTEGER NOT NULL,                      -- 1-indexed order of point in execution sequence
    type INTEGER NOT NULL DEFAULT 0,                    -- 0: Click/Tap, 1: Swipe/Curve
    x_pos INTEGER NOT NULL,                             -- Start X coordinate (pixels)
    y_pos INTEGER NOT NULL,                             -- Start Y coordinate (pixels)
    x_pos1 INTEGER DEFAULT -1,                          -- End X coordinate (pixels) for swipe (-1 if tap)
    y_pos1 INTEGER DEFAULT -1,                          -- End Y coordinate (pixels) for swipe (-1 if tap)
    delay_value INTEGER NOT NULL DEFAULT 300,           -- Delay value before action
    delay_unit INTEGER NOT NULL DEFAULT 0,              -- 0: Milliseconds, 1: Seconds, 2: Minutes
    duration INTEGER NOT NULL DEFAULT 0,                -- Swipe gesture stroke duration in ms (0 for tap)
    CONSTRAINT fk_config FOREIGN KEY (configuration_id) 
        REFERENCES configurations(id) ON DELETE CASCADE
);

-- Index for high-performance sequence fetching
CREATE INDEX IF NOT EXISTS idx_targets_config ON targets(configuration_id, target_order);

-- 3. Table: app_settings (Stores Global Key-Value Configuration)
CREATE TABLE IF NOT EXISTS app_settings (
    setting_key VARCHAR(100) PRIMARY KEY,
    setting_value TEXT NOT NULL,
    data_type VARCHAR(20) NOT NULL DEFAULT 'STRING',    -- INTEGER, BOOLEAN, STRING, FLOAT
    description TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Table: billing_purchases (Stores In-App Purchase Records & License Verification)
CREATE TABLE IF NOT EXISTS billing_purchases (
    order_id VARCHAR(100) PRIMARY KEY,
    package_name VARCHAR(100) NOT NULL,
    product_id VARCHAR(100) NOT NULL,                   -- SKU: premium_upgrade
    purchase_time BIGINT NOT NULL,
    purchase_state INTEGER NOT NULL DEFAULT 1,          -- 1: Purchased, 2: Cancelled, 3: Pending
    purchase_token TEXT NOT NULL,
    acknowledged BOOLEAN NOT NULL DEFAULT TRUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Table: remote_config_cache (Stores Synced RemoteConfig Feature Flags)
CREATE TABLE IF NOT EXISTS remote_config_cache (
    config_key VARCHAR(100) PRIMARY KEY,
    config_value TEXT NOT NULL,
    synced_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

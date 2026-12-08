-- where an order came from: live (default), sim (simulator), backfill (generated history)
ALTER TABLE orders ADD COLUMN source ENUM('live','sim','backfill') NOT NULL DEFAULT 'live';
ALTER TABLE orders ADD INDEX idx_source_time (source, created_at);

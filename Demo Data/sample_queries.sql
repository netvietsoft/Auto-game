-- ============================================================================
-- SQL SAMPLE QUERIES: Auto Clicker Data Management & Analytics
-- ============================================================================

-- 1. Insert a New Configuration
INSERT INTO configurations (id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection)
VALUES (4, 'Game Quest Auto Tap', 2, 0, 100, TRUE);

-- 2. Insert Tap & Swipe Targets for the Configuration
INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
VALUES 
(4, 1, 0, 500, 800, -1, -1, 200, 0, 0),             -- Tap point 1 with 200ms delay
(4, 2, 0, 500, 1200, -1, -1, 300, 0, 0),            -- Tap point 2 with 300ms delay
(4, 3, 1, 900, 1500, 100, 1500, 2, 1, 450);         -- Swipe from right to left with 2s delay, 450ms duration

-- 3. Query All Targets of a Specific Configuration Ordered by Sequence
SELECT 
    t.target_order,
    CASE WHEN t.type = 0 THEN 'TAP' ELSE 'SWIPE' END AS action_type,
    t.x_pos AS start_x,
    t.y_pos AS start_y,
    CASE WHEN t.type = 1 THEN t.x_pos1 ELSE NULL END AS end_x,
    CASE WHEN t.type = 1 THEN t.y_pos1 ELSE NULL END AS end_y,
    t.delay_value,
    CASE t.delay_unit 
        WHEN 0 THEN 'ms' 
        WHEN 1 THEN 'sec' 
        WHEN 2 THEN 'min' 
    END AS delay_unit,
    t.duration AS swipe_duration_ms
FROM targets t
WHERE t.configuration_id = 4
ORDER BY t.target_order ASC;

-- 4. Calculate Total Estimated Duration for One Full Loop Execution
SELECT 
    c.id,
    c.name,
    COUNT(t.id) AS total_targets,
    SUM(
        CASE t.delay_unit
            WHEN 0 THEN t.delay_value
            WHEN 1 THEN t.delay_value * 1000
            WHEN 2 THEN t.delay_value * 60000
        END + t.duration + 10 -- 10ms tap duration
    ) AS loop_duration_ms
FROM configurations c
LEFT JOIN targets t ON c.id = t.configuration_id
GROUP BY c.id, c.name;

-- 5. Query Active Pro Users / Subscriptions
SELECT 
    order_id, 
    product_id, 
    datetime(purchase_time/1000, 'unixepoch') AS purchase_date,
    is_active
FROM billing_purchases
WHERE is_active = TRUE;

-- 6. Full Export of Configuration to JSON structure (SQLite JSON function)
SELECT json_object(
    'id', c.id,
    'name', c.name,
    'stopConditionChecked', c.stop_condition_checked,
    'timeValue', c.time_value,
    'numberOfCycles', c.number_of_cycles,
    'antiDetection', c.anti_detection,
    'targets', (
        SELECT json_group_array(
            json_object(
                'type', t.type,
                'xPos', t.x_pos,
                'yPos', t.y_pos,
                'xPos1', t.x_pos1,
                'yPos1', t.y_pos1,
                'delayValue', t.delay_value,
                'delayUnit', t.delay_unit,
                'duration', t.duration
            )
        )
        FROM targets t
        WHERE t.configuration_id = c.id
        ORDER BY t.target_order ASC
    )
) AS exported_json
FROM configurations c
WHERE c.id = 0;

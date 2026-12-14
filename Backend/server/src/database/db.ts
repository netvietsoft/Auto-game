import Database from 'better-sqlite3';
import path from 'path';

const dbPath = path.join(process.cwd(), 'nextai_control_plane.db');
export const db = new Database(dbPath);

// Enable WAL mode for high concurrency
db.pragma('journal_mode = WAL');

export function initializeDatabase() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS users (
      user_id TEXT PRIMARY KEY,
      email TEXT UNIQUE,
      display_name TEXT NOT NULL,
      password_hash TEXT,
      role TEXT DEFAULT 'user', -- 'admin' or 'user'
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS devices (
      device_id TEXT PRIMARY KEY,
      user_id TEXT REFERENCES users(user_id),
      device_name TEXT NOT NULL,
      platform TEXT NOT NULL, -- 'android', 'windows', 'emulator'
      app_version TEXT NOT NULL,
      ip_address TEXT,
      is_online INTEGER DEFAULT 0,
      last_active DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS configurations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id TEXT REFERENCES users(user_id),
      name TEXT NOT NULL,
      stop_condition_checked INTEGER DEFAULT 0,
      time_value INTEGER DEFAULT 300,
      number_of_cycles INTEGER DEFAULT 10,
      anti_detection INTEGER DEFAULT 1,
      is_public INTEGER DEFAULT 0,
      tags TEXT DEFAULT 'Game,Farm',
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS targets (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      configuration_id INTEGER REFERENCES configurations(id) ON DELETE CASCADE,
      target_order INTEGER NOT NULL,
      type INTEGER DEFAULT 0, -- 0: Tap, 1: Swipe
      x_pos INTEGER NOT NULL,
      y_pos INTEGER NOT NULL,
      x_pos1 INTEGER DEFAULT -1,
      y_pos1 INTEGER DEFAULT -1,
      delay_value INTEGER DEFAULT 300,
      delay_unit INTEGER DEFAULT 0, -- 0: ms, 1: s, 2: min
      duration INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS billing_subscriptions (
      order_id TEXT PRIMARY KEY,
      user_id TEXT REFERENCES users(user_id),
      device_id TEXT,
      package_name TEXT NOT NULL,
      product_id TEXT NOT NULL, -- 'premium_upgrade', 'pro_monthly', 'vip_gaming'
      purchase_time INTEGER NOT NULL,
      purchase_state INTEGER DEFAULT 1,
      purchase_token TEXT NOT NULL,
      acknowledged INTEGER DEFAULT 1,
      is_active INTEGER DEFAULT 1,
      daily_vlm_quota INTEGER DEFAULT 500,
      used_vlm_quota INTEGER DEFAULT 0,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS app_settings (
      setting_key TEXT PRIMARY KEY,
      setting_value TEXT NOT NULL,
      data_type TEXT NOT NULL,
      description TEXT,
      updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS storage_files (
      file_id TEXT PRIMARY KEY,
      file_name TEXT NOT NULL,
      file_type TEXT NOT NULL,
      file_size INTEGER NOT NULL,
      r2_url TEXT NOT NULL,
      uploader_id TEXT,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
  `);

  // Seed default Admin user if not exists
  const checkAdmin = db.prepare('SELECT COUNT(*) as count FROM users WHERE role = ?').get('admin') as { count: number };
  if (checkAdmin.count === 0) {
    db.prepare(`
      INSERT INTO users (user_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, ?, ?)
    `).run('usr_admin_001', 'admin@nextai.technology', 'NextAI System Administrator', 'admin123_hash', 'admin');

    db.prepare(`
      INSERT INTO users (user_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, ?, ?)
    `).run('usr_demo_002', 'gamer@nextai.technology', 'Alex Pro Player', 'gamer123_hash', 'user');

    // Seed sample configurations
    const insertConfig = db.prepare(`
      INSERT INTO configurations (id, user_id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection, is_public, tags)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);
    insertConfig.run(1, 'usr_demo_002', 'Genshin Auto Domain Farm', 2, 0, 20, 1, 1, 'RPG,Gacha,AutoFarm');
    insertConfig.run(2, 'usr_demo_002', 'Telegram Blum Coin Tapper', 0, 0, 0, 1, 1, 'Telegram,TapTap');
    insertConfig.run(3, 'usr_demo_002', 'Candy Crush 5-Combo Solver', 1, 600, 0, 1, 1, 'Match3,Puzzle,AI');

    // Seed targets
    const insertTarget = db.prepare(`
      INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);
    insertTarget.run(1, 1, 0, 540, 960, -1, -1, 200, 0, 0);
    insertTarget.run(1, 2, 0, 920, 480, -1, -1, 500, 0, 0);
    insertTarget.run(1, 3, 1, 300, 1500, 800, 1500, 300, 0, 400);

    insertTarget.run(2, 1, 0, 400, 1100, -1, -1, 80, 0, 0);
    insertTarget.run(2, 2, 0, 680, 1100, -1, -1, 80, 0, 0);

    // Seed devices
    const insertDevice = db.prepare(`
      INSERT INTO devices (device_id, user_id, device_name, platform, app_version, ip_address, is_online)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `);
    insertDevice.run('dev_android_s24', 'usr_demo_002', 'Samsung Galaxy S24 Ultra', 'android', '2.3.0', '192.168.1.45', 1);
    insertDevice.run('dev_win_pc01', 'usr_demo_002', 'Gaming Rig RTX 4090', 'windows', '1.0.0', '192.168.1.10', 1);

    // Seed app settings & Remote Config
    const insertSetting = db.prepare(`
      INSERT INTO app_settings (setting_key, setting_value, data_type, description)
      VALUES (?, ?, ?, ?)
    `);
    insertSetting.run('paid_premium_upgrade', 'true', 'boolean', 'Server-verified Premium IAP status');
    insertSetting.run('ai_vlm_engine_enabled', 'true', 'boolean', 'Enable Gemini 2.0 Flash VLM Gaming Agent');
    insertSetting.run('admob_app_id', 'ca-app-pub-4943962635955627~8785461973', 'string', 'Official AdMob App ID');
    insertSetting.run('admob_interstitial_enabled', 'false', 'boolean', 'Disable interstitial ads for pro users');
    insertSetting.run('anti_cheat_jitter_default_px', '8', 'integer', 'Default Bézier curve jitter offset range in pixels');

    // Seed sample media files
    const insertFile = db.prepare(`
      INSERT INTO storage_files (file_id, file_name, file_type, file_size, r2_url, uploader_id)
      VALUES (?, ?, ?, ?, ?, ?)
    `);
    insertFile.run('fl_yolo_model_v11', 'yolov11n_game_detector.tflite', 'model/tflite', 4829100, 'https://r2.nextai.technology/models/yolov11n_game.tflite', 'usr_admin_001');
    insertFile.run('fl_icon_floating_menu', 'ic_nextai_floating_overlay.png', 'image/png', 24800, 'https://r2.nextai.technology/icons/overlay.png', 'usr_admin_001');
  }
}

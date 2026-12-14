import { DatabaseSync } from 'node:sqlite';
import path from 'node:path';

const dbPath = path.join(process.cwd(), 'nextai_control_plane.db');
export const db = new DatabaseSync(dbPath);

export function initializeDatabase() {
  db.exec(`
    CREATE TABLE IF NOT EXISTS users (
      user_id TEXT PRIMARY KEY,
      email TEXT UNIQUE,
      display_name TEXT NOT NULL,
      password_hash TEXT,
      role TEXT DEFAULT 'user',
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS devices (
      device_id TEXT PRIMARY KEY,
      user_id TEXT,
      device_name TEXT NOT NULL,
      platform TEXT NOT NULL,
      app_version TEXT NOT NULL,
      ip_address TEXT,
      is_online INTEGER DEFAULT 0,
      last_active DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS configurations (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      user_id TEXT,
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
      configuration_id INTEGER,
      target_order INTEGER NOT NULL,
      type INTEGER DEFAULT 0,
      x_pos INTEGER NOT NULL,
      y_pos INTEGER NOT NULL,
      x_pos1 INTEGER DEFAULT -1,
      y_pos1 INTEGER DEFAULT -1,
      delay_value INTEGER DEFAULT 300,
      delay_unit INTEGER DEFAULT 0,
      duration INTEGER DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS billing_subscriptions (
      order_id TEXT PRIMARY KEY,
      user_id TEXT,
      device_id TEXT,
      package_name TEXT NOT NULL,
      product_id TEXT NOT NULL,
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

    CREATE TABLE IF NOT EXISTS plans (
      plan_id TEXT PRIMARY KEY,
      name TEXT NOT NULL,
      price REAL NOT NULL,
      currency TEXT DEFAULT 'USD',
      billing_cycle TEXT DEFAULT 'monthly',
      daily_vlm_quota INTEGER DEFAULT 500,
      concurrent_agents INTEGER DEFAULT 1,
      device_slots INTEGER DEFAULT 1,
      features_json TEXT NOT NULL,
      is_active INTEGER DEFAULT 1,
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );

    CREATE TABLE IF NOT EXISTS api_keys (
      key_id TEXT PRIMARY KEY,
      provider TEXT NOT NULL,
      key_name TEXT NOT NULL,
      api_key_secret TEXT NOT NULL,
      model_name TEXT NOT NULL,
      is_active INTEGER DEFAULT 1,
      usage_count INTEGER DEFAULT 0,
      last_tested_at DATETIME,
      status TEXT DEFAULT 'healthy',
      created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
  `);

  // Seed Admin user if empty
  const checkAdmin = db.prepare("SELECT COUNT(*) as count FROM users WHERE role = 'admin'").get();
  if (!checkAdmin || checkAdmin.count === 0) {
    db.prepare(`
      INSERT INTO users (user_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, ?, ?)
    `).run('usr_admin_001', 'admin@nextai.technology', 'NextAI System Administrator', 'admin123_hash', 'admin');

    db.prepare(`
      INSERT INTO users (user_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, ?, ?)
    `).run('usr_demo_002', 'gamer@nextai.technology', 'Alex Pro Player', 'gamer123_hash', 'user');

    // Configurations
    db.prepare(`
      INSERT INTO configurations (id, user_id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection, is_public, tags)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(1, 'usr_demo_002', 'Genshin Auto Domain Farm', 2, 0, 20, 1, 1, 'RPG,Gacha,AutoFarm');

    db.prepare(`
      INSERT INTO configurations (id, user_id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection, is_public, tags)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(2, 'usr_demo_002', 'Telegram Blum Coin Tapper', 0, 0, 0, 1, 1, 'Telegram,TapTap');

    db.prepare(`
      INSERT INTO configurations (id, user_id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection, is_public, tags)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(3, 'usr_demo_002', 'Candy Crush 5-Combo Solver', 1, 600, 0, 1, 1, 'Match3,Puzzle,AI');

    // Targets
    db.prepare(`
      INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(1, 1, 0, 540, 960, -1, -1, 200, 0, 0);

    db.prepare(`
      INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(1, 2, 0, 920, 480, -1, -1, 500, 0, 0);

    db.prepare(`
      INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `).run(1, 3, 1, 300, 1500, 800, 1500, 300, 0, 400);

    // Devices
    db.prepare(`
      INSERT INTO devices (device_id, user_id, device_name, platform, app_version, ip_address, is_online)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `).run('dev_android_s24', 'usr_demo_002', 'Samsung Galaxy S24 Ultra', 'android', '2.3.0', '192.168.1.45', 1);

    db.prepare(`
      INSERT INTO devices (device_id, user_id, device_name, platform, app_version, ip_address, is_online)
      VALUES (?, ?, ?, ?, ?, ?, ?)
    `).run('dev_win_pc01', 'usr_demo_002', 'Gaming Rig RTX 4090', 'windows', '1.0.0', '192.168.1.10', 1);

    // App Settings
    db.prepare(`
      INSERT INTO app_settings (setting_key, setting_value, data_type, description)
      VALUES (?, ?, ?, ?)
    `).run('paid_premium_upgrade', 'true', 'boolean', 'Server-verified Premium IAP status');

    db.prepare(`
      INSERT INTO app_settings (setting_key, setting_value, data_type, description)
      VALUES (?, ?, ?, ?)
    `).run('ai_vlm_engine_enabled', 'true', 'boolean', 'Enable Gemini 2.0 Flash VLM Gaming Agent');

    db.prepare(`
      INSERT INTO app_settings (setting_key, setting_value, data_type, description)
      VALUES (?, ?, ?, ?)
    `).run('admob_app_id', 'ca-app-pub-4943962635955627~8785461973', 'string', 'Official AdMob App ID');

    db.prepare(`
      INSERT INTO app_settings (setting_key, setting_value, data_type, description)
      VALUES (?, ?, ?, ?)
    `).run('anti_cheat_jitter_default_px', '8', 'integer', 'Default Bézier curve jitter offset range in pixels');

    // Storage Files
    db.prepare(`
      INSERT INTO storage_files (file_id, file_name, file_type, file_size, r2_url, uploader_id)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run('fl_yolo_model_v11', 'yolov11n_game_detector.tflite', 'model/tflite', 4829100, 'https://r2.nextai.technology/models/yolov11n_game.tflite', 'usr_admin_001');

    db.prepare(`
      INSERT INTO storage_files (file_id, file_name, file_type, file_size, r2_url, uploader_id)
      VALUES (?, ?, ?, ?, ?, ?)
    `).run('fl_icon_floating_menu', 'ic_nextai_floating_overlay.png', 'image/png', 24800, 'https://r2.nextai.technology/icons/overlay.png', 'usr_admin_001');
  }

  // Seed Plans if table empty
  const checkPlans = db.prepare("SELECT COUNT(*) as count FROM plans").get();
  if (!checkPlans || checkPlans.count === 0) {
    const defaultPlans = [
      {
        plan_id: 'plan_free',
        name: 'NextAI Free Tier',
        price: 0.0,
        currency: 'USD',
        billing_cycle: 'free',
        daily_vlm_quota: 20,
        concurrent_agents: 1,
        device_slots: 1,
        features_json: JSON.stringify([
          'Bézier Anti-Detection Curve',
          '20 AI Vision (Gemini VLM) calls/day',
          'Single App Overlay Controls',
          'AdMob Banner Ads Enabled'
        ]),
        is_active: 1
      },
      {
        plan_id: 'plan_starter_monthly',
        name: 'Starter Agent Pro',
        price: 9.99,
        currency: 'USD',
        billing_cycle: 'monthly',
        daily_vlm_quota: 200,
        concurrent_agents: 1,
        device_slots: 2,
        features_json: JSON.stringify([
          '200 Gemini 2.0 Flash VLM calls/day',
          'Ad-Free Gaming Experience',
          'Unlimited Tap & Multi-point Scripts',
          'Cloud Script Sync & Backup',
          '2 Device Slots (Android + PC)'
        ]),
        is_active: 1
      },
      {
        plan_id: 'plan_pro_monthly',
        name: 'Pro Gamer AI (Monthly)',
        price: 19.99,
        currency: 'USD',
        billing_cycle: 'monthly',
        daily_vlm_quota: 1000,
        concurrent_agents: 3,
        device_slots: 5,
        features_json: JSON.stringify([
          '1,000 Gemini 2.0 Flash VLM calls/day',
          'YOLOv11 On-device Vision Model',
          '3 Concurrent Agents (Multi-instance Farm)',
          '5 Device Slots (Android, PC, LDPlayer)',
          'Priority Discord & Telegram Support',
          'Recovery Engine R0-R6 Auto Unstuck'
        ]),
        is_active: 1
      },
      {
        plan_id: 'plan_pro_yearly',
        name: 'Pro Gamer AI (Yearly Pass)',
        price: 159.99,
        currency: 'USD',
        billing_cycle: 'yearly',
        daily_vlm_quota: 1500,
        concurrent_agents: 5,
        device_slots: 8,
        features_json: JSON.stringify([
          '1,500 Gemini 2.0 Flash VLM calls/day',
          'Save 33% (2 Months Free included)',
          '5 Concurrent Agents Multi-boxing',
          '8 Device Slots across all platforms',
          'Early Access to Game Skill Marketplace',
          'VIP Cloudflare R2 Fast Download'
        ]),
        is_active: 1
      },
      {
        plan_id: 'plan_team_monthly',
        name: 'Studio & MMO Team Pass',
        price: 99.99,
        currency: 'USD',
        billing_cycle: 'monthly',
        daily_vlm_quota: 5000,
        concurrent_agents: 15,
        device_slots: 25,
        features_json: JSON.stringify([
          '5,000 Gemini 2.0 Flash VLM calls/day',
          '15 Concurrent Multi-boxing Agents',
          '25 Device Slots for Gaming Studio/Farm',
          'Custom Skill DSL Generator & API Access',
          'Dedicated Private Cloud Instance & SLA 99.9%'
        ]),
        is_active: 1
      }
    ];

    const insertPlan = db.prepare(`
      INSERT INTO plans (plan_id, name, price, currency, billing_cycle, daily_vlm_quota, concurrent_agents, device_slots, features_json, is_active)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);

    for (const p of defaultPlans) {
      insertPlan.run(p.plan_id, p.name, p.price, p.currency, p.billing_cycle, p.daily_vlm_quota, p.concurrent_agents, p.device_slots, p.features_json, p.is_active);
    }
  }

  // Seed API Keys if table empty
  const checkKeys = db.prepare("SELECT COUNT(*) as count FROM api_keys").get();
  if (!checkKeys || checkKeys.count === 0) {
    const defaultKeys = [
      {
        key_id: 'key_gemini_prod_01',
        provider: 'gemini',
        key_name: 'Google Gemini 2.0 Flash (Primary VLM Engine)',
        api_key_secret: 'AIzaSyA8B9C0D1E2F3G4H5I6J7K8L9M0N1O2P3Q4',
        model_name: 'gemini-2.0-flash',
        is_active: 1,
        usage_count: 14820,
        status: 'healthy'
      },
      {
        key_id: 'key_anthropic_claude_01',
        provider: 'anthropic',
        key_name: 'Anthropic Claude 3.5 Sonnet (Skill Generator)',
        api_key_secret: 'sk-ant-api03-X89J21KmNpL0482BvAzQ009981K109-AA',
        model_name: 'claude-3-5-sonnet-20241022',
        is_active: 1,
        usage_count: 3290,
        status: 'healthy'
      },
      {
        key_id: 'key_openai_gpt4o_01',
        provider: 'openai',
        key_name: 'OpenAI GPT-4o Vision (Fallback Agent)',
        api_key_secret: 'sk-proj-9821hjkla9821jkhasdf9872134kllajsdf',
        model_name: 'gpt-4o',
        is_active: 1,
        usage_count: 850,
        status: 'healthy'
      },
      {
        key_id: 'key_deepseek_v3_01',
        provider: 'deepseek',
        key_name: 'DeepSeek V3 (State Reasoning & Math Solver)',
        api_key_secret: 'sk-ds-8821940128409128301293812039',
        model_name: 'deepseek-chat',
        is_active: 1,
        usage_count: 5210,
        status: 'healthy'
      },
      {
        key_id: 'key_admob_pub_01',
        provider: 'admob',
        key_name: 'Google AdMob Banner & Interstitial App ID',
        api_key_secret: 'ca-app-pub-4943962635955627~8785461973',
        model_name: 'admob-sdk-v23',
        is_active: 1,
        usage_count: 42100,
        status: 'healthy'
      },
      {
        key_id: 'key_cloudflare_r2_01',
        provider: 'cloudflare_r2',
        key_name: 'Cloudflare R2 Object Storage (Model & Assets Bucket)',
        api_key_secret: 'r2_sec_9918230192830192830192830129',
        model_name: 'nextai-media-bucket',
        is_active: 1,
        usage_count: 12040,
        status: 'healthy'
      }
    ];

    const insertKey = db.prepare(`
      INSERT INTO api_keys (key_id, provider, key_name, api_key_secret, model_name, is_active, usage_count, status, last_tested_at)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
    `);

    for (const k of defaultKeys) {
      insertKey.run(k.key_id, k.provider, k.key_name, k.api_key_secret, k.model_name, k.is_active, k.usage_count, k.status);
    }
  }
}


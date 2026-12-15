import { db } from '../database/db.js';

/**
 * AI Game Agent Vision & Tactical Decision Gateway Controller
 * Bộ điều khiển Cổng Thị giác & Ra quyết định Chiến thuật cho AI Game Agent (TASK-046)
 *
 * Architecture / Kiến trúc:
 * - Serves BOTH Windows Hybrid Agent (`apps/windows-agent/`) and Android Client (`apps/android/`).
 * - Phục vụ đồng thời Windows Hybrid Agent và ứng dụng Android (Một bộ não - Nhiều cơ thể).
 * - Uses active credentials from `api_keys` or environment variables (never hardcoded secrets).
 * - Strictly refuses CAPTCHA/anti-bot bypass: immediately yields control via `pause_human`.
 */

const TELEMETRY_RING_MAX = 200;
const telemetryEvents = [];

// Distilled Stage Playbooks & Safety Critic (TASK-048)
// Sổ tay tri thức theo ải đã chưng cất và bộ lọc an toàn chống lưu quy tắc vượt CAPTCHA/anti-cheat
const UNSAFE_LESSON_RE = /(?:bypass\s+captcha|solve\s+captcha|anti[- ]?cheat\s+bypass|memory\s+inject|hook\s+kernel|spoof\s+hwid|vượt\s+captcha|phá\s+anti[- ]?cheat)/i;
const PLAYBOOK_STORE = {
  diablo4_arpg_farm: {
    profile_id: 'diablo4_arpg_farm',
    version: '1.0',
    verified_rules: [
      {
        lesson_id: 'd4_bp_01_resource_rotation',
        kind: 'best_practice',
        stage_tags: ['combat', 'global'],
        summary: 'Cycle Right-Click core spender (>=30% Spirit) and Left-Click basic generator (<30% Spirit)',
        recommended_action: 'Use R spender on high resource, L generator on low resource',
        evidence_frames: 91,
        verified: true
      },
      {
        lesson_id: 'd4_bp_02_minimap_vector',
        kind: 'best_practice',
        stage_tags: ['navigation', 'global'],
        summary: 'Navigate along top-right minimap golden GPS vector instead of static fixed clicks',
        recommended_action: 'Move along projected minimap heading vector',
        evidence_frames: 60,
        verified: true
      }
    ],
    errors_to_avoid: [
      {
        lesson_id: 'd4_err_01_hud_icon_false_enemy',
        kind: 'error_to_avoid',
        stage_tags: ['combat', 'navigation', 'global'],
        summary: 'Ignore red square Helltide cinder / event icons near top-right minimap',
        recommended_action: 'Require horizontal bar aspect ratio >= 1.8',
        evidence_frames: 40,
        verified: true
      },
      {
        lesson_id: 'd4_err_02_map_occludes_hp',
        kind: 'error_to_avoid',
        stage_tags: ['inventory', 'global'],
        summary: 'Fullscreen World Map (Tab) covers bottom-left HP orb and reads false low HP',
        recommended_action: 'Check modal state before HP survival and tap ESC to close',
        evidence_frames: 15,
        verified: true
      }
    ],
    candidates: []
  },
  web_news_reader: {
    profile_id: 'web_news_reader',
    version: '1.0',
    verified_rules: [
      {
        lesson_id: 'news_bp_01_editorial_roi',
        kind: 'best_practice',
        stage_tags: ['web_feed', 'global'],
        summary: 'Detect article thumbnails inside editorial 12%-68% width ROI to avoid right sidebar ads',
        recommended_action: 'Click center-left editorial article cards and skip right sidebar',
        evidence_frames: 16,
        verified: true
      }
    ],
    errors_to_avoid: [
      {
        lesson_id: 'news_err_01_notification_bubble',
        kind: 'error_to_avoid',
        stage_tags: ['web_feed', 'global'],
        summary: 'Ignore small notification permission popups (<500x350) in FocusGuard',
        recommended_action: 'Lock onto main browser window >= 500x350',
        evidence_frames: 18,
        verified: true
      }
    ],
    candidates: []
  },
  poe2_campaign_wasd: {
    profile_id: 'poe2_campaign_wasd',
    version: '1.0',
    verified_rules: [
      {
        lesson_id: 'poe2_bp_01_dual_flask_hotkeys',
        kind: 'best_practice',
        stage_tags: ['combat', 'global'],
        summary: 'PoE 2 uses 2 manual flasks: Key 1 (Life Flask) & Key 2 (Mana Flask); Charms trigger automatically',
        recommended_action: 'Press 1 when Life <= 58%, press 2 when Mana <= 25%; use Q/E/R/T for active skills',
        evidence_frames: 12,
        verified: true
      },
      {
        lesson_id: 'poe2_bp_02_wasd_aim_separation',
        kind: 'best_practice',
        stage_tags: ['combat', 'navigation', 'global'],
        summary: 'Move/kite with WASD independently while keeping mouse aimed on enemies/bosses',
        recommended_action: 'Backpedal with WASD when mobs close in; Spacebar Dodge Roll physically out of Red-Flash AoEs',
        evidence_frames: 12,
        verified: true
      },
      {
        lesson_id: 'poe2_bp_04_town_loop_well_hooded_salvage',
        kind: 'best_practice',
        stage_tags: ['inventory', 'blacksmith', 'global'],
        summary: 'Town loop: Click The Well (refill flasks) -> Ctrl+Click Hooded One (free ID) -> Salvage Bench (Superior/Socketed)',
        recommended_action: 'Never leave town without clicking The Well because flasks do not auto-refill in PoE 2',
        evidence_frames: 10,
        verified: true
      },
      {
        lesson_id: 'poe2_bp_07_minimap_lidar_raycast',
        kind: 'best_practice',
        stage_tags: ['navigation', 'global'],
        summary: 'Use 24-ray Minimap LiDAR over PoE 2 lavender-slate wall contours and cyan river edges plus playfield water/bush walkability filtering',
        recommended_action: 'Cast 24 radial rays from player orange X marker on minimap, pick widest open corridor center, and reject foaming river water or dark thickets',
        evidence_frames: 71,
        verified: true
      }
    ],
    errors_to_avoid: [
      {
        lesson_id: 'poe2_err_01_red_flash_unblockable',
        kind: 'error_to_avoid',
        stage_tags: ['combat', 'global'],
        summary: 'Boss Red-Flash telegraphs are unblockable — never stand and block them',
        recommended_action: 'Animation-cancel with directional WASD + Spacebar Dodge Roll outside the slam radius',
        evidence_frames: 12,
        verified: true
      },
      {
        lesson_id: 'poe2_err_02_well_no_auto_refill',
        kind: 'error_to_avoid',
        stage_tags: ['navigation', 'inventory', 'global'],
        summary: 'Returning to town does NOT auto-refill flasks in PoE 2',
        recommended_action: 'Click The Well in camp/town before entering boss zones or Atlas Waystones',
        evidence_frames: 10,
        verified: true
      }
    ],
    candidates: []
  }
};

// Built-in game automation profiles / Các hồ sơ tự động hóa game tích hợp sẵn
const BUILTIN_GAME_PROFILES = [
  {
    profile_id: 'diablo4_arpg_farm',
    name: 'Diablo IV / ARPG Dynamic Farm (Groktimus Pattern)',
    genre: 'PC_ARPG',
    platform: 'windows',
    description:
      'Hybrid 2-Tier ARPG farming profile: dynamic healthbar targeting, HP/Spirit orb monitoring, Q potion, L/R generator-spender cycling, 1-4 skill rotation, minimap heading, loot pickup & town salvage.',
    default_hotkeys: {
      potion: 'q',
      evade: 'space',
      skills: ['1', '2', '3', '4'],
      mount: 'z',
      town_portal: 't',
      inventory: 'i',
      map: 'tab',
      kill_switch: 'f8'
    }
  },
  {
    profile_id: 'generic_arpg_pc',
    name: 'Generic PC ARPG / MMORPG Farm (MU / Vo Lam / POE)',
    genre: 'PC_ARPG',
    platform: 'windows',
    description:
      'Customizable PC ARPG/MMORPG farming profile with normalized HUD ROIs, enemy healthbar tracking, Bezier mouse control, and scancode skill casting.',
    default_hotkeys: {
      potion: 'q',
      evade: 'space',
      skills: ['1', '2', '3', '4'],
      loot: 'alt',
      kill_switch: 'f8'
    }
  },
  {
    profile_id: 'classic_autoclick',
    name: 'Classic Auto-Click & Multi-Point Bezier Mode',
    genre: 'UTILITY_AUTOCLICK',
    platform: 'windows_and_android',
    description:
      'Backward-compatible single/multi-target auto-clicker upgraded with Cubic Bezier movement and biological jitter.',
    default_hotkeys: {
      kill_switch: 'f8'
    }
  },
  {
    profile_id: 'web_news_reader',
    name: 'AI Web News Reader (Desktop Vision + Bezier + Wheel Scroll)',
    genre: 'WEB_NEWS_READER',
    platform: 'windows',
    description:
      'Safe live desktop demo profile: visually detects news article cards on a browser page, clicks with smooth Cubic Bezier trajectories, scrolls naturally with Win32 mouse wheel, and returns with Alt+Left.',
    default_hotkeys: {
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'macos_arpg_farm',
    name: 'macOS ARPG / MMORPG Dynamic Farm (Quartz CGEvent + Retina 2x)',
    genre: 'PC_ARPG',
    platform: 'macos',
    description:
      'Native macOS Hybrid 2-Tier ARPG farming profile using Apple Quartz CoreGraphics CGEvent, Retina 2x logical-point normalization, Q/Space survival, 1-4 skills, and L/R resource-aware attacks.',
    default_hotkeys: {
      potion: 'q',
      evade: 'space',
      skills: ['1', '2', '3', '4'],
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'macos_web_news_reader',
    name: 'macOS AI Web News Reader (Safari / Chrome / Arc — Quartz + Cmd+Left)',
    genre: 'WEB_NEWS_READER',
    platform: 'macos',
    description:
      'Native macOS vision news reader using Quartz Bezier mouse curves, CGEvent smooth wheel scrolling, Retina 2x normalization, and Cmd+Left browser navigation.',
    default_hotkeys: {
      back_combo: 'cmd+left',
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'poe2_campaign_wasd',
    name: 'Path of Exile 2 — Campaign & Atlas WASD Kiter (Ranger / Mercenary / Sorceress / Witch)',
    genre: 'POE2_ARPG',
    platform: 'windows',
    description:
      'Distilled Path of Exile 2 profile: WASD + independent mouse aiming, Life Flask (1), Mana Flask (2), Spacebar Dodge Roll out of Red-Flash AoEs, Q/E/R/T skills, Acts 1-6 & Atlas Waystones playbook.',
    default_hotkeys: {
      potion: '1',
      mana_flask: '2',
      evade: 'space',
      movement_mode: 'wasd',
      skills: ['q', 'e', 'r', 't'],
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'poe2_melee_slam',
    name: 'Path of Exile 2 — Melee Slam & Heavy Stun Bruiser (Warrior / Monk / Huntress)',
    genre: 'POE2_ARPG',
    platform: 'windows',
    description:
      'Close-quarters Path of Exile 2 profile tuned for Heavy Stun buildup, Spacebar animation-canceling against Boss Red-Flash telegraphs, and Q/E/R/T burst windows.',
    default_hotkeys: {
      potion: '1',
      mana_flask: '2',
      evade: 'space',
      movement_mode: 'wasd',
      skills: ['q', 'e', 'r', 't'],
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'poe2_click_to_move',
    name: 'Path of Exile 2 — Click-to-Move Campaign & Riverbank Warrior (Minimap LiDAR)',
    genre: 'POE2_ARPG',
    platform: 'windows',
    description:
      'Live-calibrated Click-to-Move Path of Exile 2 profile (Q/W/E/R/T bar) with 24-ray Minimap LiDAR obstacle avoidance, playfield water/bush rejection, Left-Click primary attack, empty-flask detection, and Checkpoint auto-resurrect.',
    default_hotkeys: {
      potion: '1',
      mana_flask: '2',
      evade: 'space',
      movement_mode: 'click',
      skills: ['q', 'w', 'e', 'r', 't'],
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  },
  {
    profile_id: 'macos_poe2_farm',
    name: 'macOS Path of Exile 2 — WASD Campaign & Atlas Farm (CrossOver / GeForce NOW)',
    genre: 'POE2_ARPG',
    platform: 'macos',
    description:
      'Retina 2x normalized macOS Quartz CGEvent profile for Path of Exile 2 with WASD movement, Life/Mana flasks (1/2), Spacebar Dodge Roll, and Q/E/R/T skills.',
    default_hotkeys: {
      potion: '1',
      mana_flask: '2',
      evade: 'space',
      movement_mode: 'wasd',
      skills: ['q', 'e', 'r', 't'],
      kill_switch: 'f8',
      emergency_stop: 'f9'
    }
  }
];

/**
 * Check whether an API key looks like a placeholder/demo key rather than a real credential.
 * Kiểm tra xem API key có phải khóa mẫu/demo hay khóa thật để tránh gọi ra ngoài vô ích.
 */
function isPlaceholderKey(secret) {
  if (!secret || typeof secret !== 'string') return true;
  const trimmed = secret.trim();
  if (trimmed.length < 18) return true;
  return /(?:demo|placeholder|example|test_key|changeme|xxxx|dummy)/i.test(trimmed);
}

/**
 * Resolve an active multimodal VLM key from SQLite `api_keys` or environment variables.
 * Tìm khóa VLM hoạt động từ bảng `api_keys` trong SQLite hoặc biến môi trường hệ thống.
 */
function resolveActiveVisionKey(requestedProvider = null, requestedKeyId = null) {
  try {
    if (requestedKeyId) {
      const byId = db
        .prepare('SELECT * FROM api_keys WHERE key_id = ? AND is_active = 1')
        .get(requestedKeyId);
      if (byId && !isPlaceholderKey(byId.api_key_secret)) {
        return {
          source: 'db',
          key_id: byId.key_id,
          provider: String(byId.provider || '').toLowerCase(),
          model_name: byId.model_name,
          secret: byId.api_key_secret
        };
      }
    }

    const rows = db
      .prepare('SELECT * FROM api_keys WHERE is_active = 1 ORDER BY usage_count ASC, created_at DESC')
      .all();

    for (const row of rows) {
      const prov = String(row.provider || '').toLowerCase();
      if (requestedProvider && prov !== String(requestedProvider).toLowerCase()) continue;
      if (!['gemini', 'openai', 'xai', 'grok'].includes(prov)) continue;
      if (!isPlaceholderKey(row.api_key_secret)) {
        return {
          source: 'db',
          key_id: row.key_id,
          provider: prov,
          model_name: row.model_name,
          secret: row.api_key_secret
        };
      }
    }
  } catch {
    // Fall through to environment credentials
  }

  const envCandidates = [
    { provider: 'gemini', secret: process.env.GEMINI_API_KEY, model_name: process.env.GEMINI_VISION_MODEL || 'gemini-2.0-flash' },
    { provider: 'openai', secret: process.env.OPENAI_API_KEY, model_name: process.env.OPENAI_VISION_MODEL || 'gpt-4o-mini' },
    { provider: 'xai', secret: process.env.XAI_API_KEY, model_name: process.env.XAI_VISION_MODEL || 'grok-2-vision-latest' }
  ];

  for (const cand of envCandidates) {
    if (requestedProvider && cand.provider !== String(requestedProvider).toLowerCase()) continue;
    if (!isPlaceholderKey(cand.secret)) {
      return { source: 'env', key_id: null, ...cand };
    }
  }

  return null;
}

/**
 * Clamp coordinate safely inside screen bounds [0, maxVal].
 * Giới hạn tọa độ an toàn trong phạm vi khung hình game [0, maxVal].
 */
function clampInt(val, minVal, maxVal) {
  const num = Number.isFinite(Number(val)) ? Math.round(Number(val)) : Math.round((minVal + maxVal) / 2);
  return Math.max(minVal, Math.min(maxVal, num));
}

/**
 * Deterministic Tactical Planner (Offline-First / Fallback when no live cloud VLM key is active).
 * Bộ lập kế hoạch chiến thuật tất định (chạy ngoại tuyến / dự phòng khi không có VLM Cloud).
 */
function computeTacticalDecision(payload) {
  const screenW = Math.max(320, Number(payload.screen_width) || 1280);
  const screenH = Math.max(240, Number(payload.screen_height) || 720);
  const cx = Math.round(screenW * 0.5);
  const cy = Math.round(screenH * 0.5);
  const hud = payload.hud_state && typeof payload.hud_state === 'object' ? payload.hud_state : {};

  const hpPct = hud.hp_pct != null ? Number(hud.hp_pct) : 100;
  const resourcePct = hud.resource_pct != null ? Number(hud.resource_pct) : 100;
  const enemies = Array.isArray(hud.enemies) ? hud.enemies : [];
  const lootItems = Array.isArray(hud.loot_items) ? hud.loot_items : [];
  const readySkills = Array.isArray(hud.ready_skills) ? hud.ready_skills : [];
  const minimapVec = Array.isArray(hud.minimap_heading) && hud.minimap_heading.length === 2
    ? [Number(hud.minimap_heading[0]), Number(hud.minimap_heading[1])]
    : null;
  const isStuck = Boolean(hud.is_stuck);
  const isModalOpen = Boolean(hud.is_modal_open);
  const detectedState = String(hud.detected_state || 'NAVIGATION').toUpperCase();

  // 1. Loading screen — Wait patiently without spamming clicks (HP orb is occluded during load)
  // Ưu tiên 1: Màn hình tải cảnh — Chờ ổn định (quả cầu máu bị che khi đang tải)
  if (detectedState === 'LOADING' || Boolean(hud.is_loading)) {
    return {
      state: 'LOADING',
      action: 'wait',
      key: null,
      x: cx,
      y: cy,
      button: null,
      hold_ms: 500,
      reason: 'Loading screen detected — pausing inputs until viewport renders',
      confidence: 0.92,
      safety_hold: false
    };
  }

  // 2. Town / Modal screens (Blacksmith / Inventory / Fullscreen Map)
  // Checked BEFORE HP orb survival because full-screen modals/maps cover the bottom-left HP orb.
  // Ưu tiên 2: Giao diện thợ rèn / túi đồ / bản đồ toàn màn hình (kiểm trước máu để tránh báo giả)
  if (detectedState === 'BLACKSMITH') {
    return {
      state: 'BLACKSMITH',
      action: 'move_click',
      key: null,
      x: clampInt(screenW * 0.19, 0, screenW - 1),
      y: clampInt(screenH * 0.47, 0, screenH - 1),
      button: 'left',
      hold_ms: 90,
      reason: 'Blacksmith salvage panel active — clicking ALL JUNK salvage button',
      confidence: 0.84,
      safety_hold: false
    };
  }

  if (detectedState === 'INVENTORY' || isModalOpen) {
    return {
      state: 'INVENTORY',
      action: 'key_tap',
      key: 'esc',
      x: cx,
      y: cy,
      button: null,
      hold_ms: 60,
      reason: 'Inventory or fullscreen map modal open — tapping ESC to resume farming',
      confidence: 0.85,
      safety_hold: false
    };
  }

  // 3. Critical Survival — Drink Health Potion / Evade (only when HUD orbs are visible)
  // Ưu tiên 3: Sinh tồn — Uống bình máu/mana hoặc né khẩn cấp (chỉ chạy khi không bị modal che HUD)
  const isPoe2 = String(payload.game_profile || '').toLowerCase().includes('poe2');
  const lifeKey = isPoe2 ? '1' : 'q';
  const hpEvadeThresh = isPoe2 ? 38 : 35;
  const hpPotionThresh = isPoe2 ? 58 : 55;

  if (hpPct <= hpEvadeThresh) {
    return {
      state: 'COMBAT',
      action: 'key_tap',
      key: 'space',
      x: cx,
      y: cy,
      button: null,
      hold_ms: 80,
      reason: `Critical HP (${hpPct.toFixed(1)}%) — ${isPoe2 ? 'PoE 2 Spacebar Dodge Roll out of danger' : 'evading away from danger'}`,
      confidence: 0.96,
      safety_hold: false
    };
  }
  if (hpPct <= hpPotionThresh) {
    return {
      state: 'COMBAT',
      action: 'key_tap',
      key: lifeKey,
      x: cx,
      y: cy,
      button: null,
      hold_ms: 60,
      reason: `Low HP (${hpPct.toFixed(1)}%) — triggering ${isPoe2 ? 'PoE 2 Life Flask (1)' : 'health potion (Q)'}`,
      confidence: 0.95,
      safety_hold: false
    };
  }
  if (isPoe2 && resourcePct <= 25) {
    return {
      state: 'COMBAT',
      action: 'key_tap',
      key: '2',
      x: cx,
      y: cy,
      button: null,
      hold_ms: 60,
      reason: `Low Mana (${resourcePct.toFixed(1)}%) — triggering PoE 2 Mana Flask (2)`,
      confidence: 0.94,
      safety_hold: false
    };
  }

  // 4. Active Combat — Track nearest enemy healthbar, cast ready skill or cycle R/L by Resource
  // Ưu tiên 4: Giao tranh — Đuổi theo thanh máu địch, xoay chiêu theo tài nguyên
  if (enemies.length > 0) {
    const primary = enemies[0];
    const tx = clampInt(primary.x ?? cx, 20, screenW - 20);
    const ty = clampInt(primary.y ?? cy, 20, screenH - 20);

    if (readySkills.length > 0 && enemies.length >= 2) {
      const skillKey = String(readySkills[0]);
      return {
        state: 'COMBAT',
        action: 'aim_and_key',
        key: skillKey,
        x: tx,
        y: ty,
        button: null,
        hold_ms: 85,
        reason: `Combat pack (${enemies.length} targets) — aiming at (${tx},${ty}) and casting skill '${skillKey}'`,
        confidence: 0.9,
        safety_hold: false
      };
    }

    if (resourcePct >= 30) {
      return {
        state: 'COMBAT',
        action: 'hold_attack',
        key: null,
        x: tx,
        y: ty,
        button: 'right',
        hold_ms: 320,
        reason: `Target detected at (${tx},${ty}) with resource ${resourcePct.toFixed(1)}% — casting core spender (Right-Click)`,
        confidence: 0.91,
        safety_hold: false
      };
    }

    return {
      state: 'COMBAT',
      action: 'hold_attack',
      key: null,
      x: tx,
      y: ty,
      button: 'left',
      hold_ms: 280,
      reason: `Target detected at (${tx},${ty}) with low resource (${resourcePct.toFixed(1)}%) — basic generator attack (Left-Click)`,
      confidence: 0.89,
      safety_hold: false
    };
  }

  // 5. Loot pickup when playfield is safe
  // Ưu tiên 5: Nhặt vật phẩm khi đã dọn xong quái
  if (lootItems.length > 0) {
    const item = lootItems[0];
    const lx = clampInt(item.x ?? cx, 20, screenW - 20);
    const ly = clampInt(item.y ?? cy, 20, screenH - 20);
    return {
      state: 'LOOT',
      action: 'move_click',
      key: null,
      x: lx,
      y: ly,
      button: 'left',
      hold_ms: 85,
      reason: `Clicking dropped loot label (${item.label || 'item'}) at (${lx},${ly})`,
      confidence: 0.87,
      safety_hold: false
    };
  }

  // P0 Safety Gate for PoE 2: NEVER propose blind spin/patrol when minimap/localization/target is missing or ambiguous (TASK-055)
  const locStatus = String(hud.localization_status || 'OK').toUpperCase();
  const targetStatus = String(hud.target_status || 'LOCKED').toUpperCase();
  const hudBlocked = Boolean(hud.tab_overlay_open || hud.checkpoints_modal_open || hud.pause_menu_open);

  if (isPoe2 && (hudBlocked || locStatus !== 'OK' || targetStatus === 'WAIT_TARGET' || targetStatus === 'NO_TARGET')) {
    return {
      state: targetStatus === 'WAIT_TARGET' ? 'WAIT_TARGET' : 'NAVIGATION',
      action: 'wait',
      key: null,
      x: null,
      y: null,
      button: null,
      hold_ms: 160,
      reason: `PoE2 P0 Safety Gate: holding (loc=${locStatus}, target=${targetStatus}, hudBlocked=${hudBlocked})`,
      confidence: 0.96,
      safety_hold: false
    };
  }

  // 6. Anti-Stuck maneuver if character stopped moving
  // Ưu tiên 6: Xử lý kẹt vật cản (PoE 2: dừng đợi định vị lại thay vì xoay góc mù!)
  if (isStuck) {
    if (isPoe2) {
      return {
        state: 'NAVIGATION',
        action: 'wait',
        key: null,
        x: null,
        y: null,
        button: null,
        hold_ms: 160,
        reason: 'PoE2 P0/P3 Safe Navigation: stalled — holding for relocalization/A* replan instead of blind spin',
        confidence: 0.95,
        safety_hold: false
      };
    }
    const angle = ((Date.now() / 1000) % 6.283);
    const ux = clampInt(cx + Math.cos(angle) * screenW * 0.22, 40, screenW - 40);
    const uy = clampInt(cy + Math.sin(angle) * screenH * 0.22, 40, screenH - 40);
    return {
      state: 'NAVIGATION',
      action: 'move_click',
      key: 'space',
      x: ux,
      y: uy,
      button: 'left',
      hold_ms: 140,
      reason: `Anti-stuck recovery — repositioning vector toward (${ux},${uy})`,
      confidence: 0.84,
      safety_hold: false
    };
  }

  // 7. Follow verified minimap path vector (aspect-preserving projection or verified_move_xy for PoE 2)
  // Ưu tiên 7: Di chuyển theo vector dẫn đường trên minimap
  if (minimapVec && (Math.abs(minimapVec[0]) > 0.08 || Math.abs(minimapVec[1]) > 0.08)) {
    let nx;
    let ny;
    if (isPoe2 && Array.isArray(hud.verified_move_xy) && hud.verified_move_xy.length >= 2) {
      nx = clampInt(Number(hud.verified_move_xy[0]), 40, screenW - 40);
      ny = clampInt(Number(hud.verified_move_xy[1]), 40, screenH - 40);
    } else if (isPoe2) {
      const mag = Math.hypot(minimapVec[0], minimapVec[1]) || 1;
      const baseR = Math.min(screenW, screenH) * 0.28;
      nx = clampInt(screenW * 0.5 + (minimapVec[0] / mag) * baseR, 60, screenW - 60);
      ny = clampInt(screenH * 0.47 + (minimapVec[1] / mag) * baseR, 60, Math.round(screenH * 0.78));
    } else {
      nx = clampInt(cx + minimapVec[0] * screenW * 0.28, 40, screenW - 40);
      ny = clampInt(cy + minimapVec[1] * screenH * 0.28, 40, screenH - 40);
    }
    return {
      state: 'NAVIGATION',
      action: 'hold_move',
      key: null,
      x: nx,
      y: ny,
      button: 'left',
      hold_ms: 360,
      reason: `Following minimap heading (${minimapVec[0].toFixed(2)}, ${minimapVec[1].toFixed(2)}) toward (${nx},${ny})`,
      confidence: 0.86,
      safety_hold: false
    };
  }

  // 8. For PoE 2 NEVER drift blindly when no verified heading exists; hold cleanly (P0)!
  if (isPoe2) {
    return {
      state: 'WAIT_TARGET',
      action: 'wait',
      key: null,
      x: null,
      y: null,
      button: null,
      hold_ms: 160,
      reason: 'PoE2 P0 Safe Navigation: no verified minimap heading — holding instead of blind patrol drift',
      confidence: 0.96,
      safety_hold: false
    };
  }

  // 8b. Default patrol drift forward-right (non-PoE2 fallback)
  const px = clampInt(cx + screenW * 0.16, 40, screenW - 40);
  const py = clampInt(cy - screenH * 0.08, 40, screenH - 40);
  return {
    state: 'NAVIGATION',
    action: 'hold_move',
    key: null,
    x: px,
    y: py,
    button: 'left',
    hold_ms: 300,
    reason: `Patrolling open zone toward (${px},${py})`,
    confidence: 0.72,
    safety_hold: false
  };
}

/**
 * Call a real Cloud Vision-LLM provider (Gemini / OpenAI / xAI Grok) when a valid key + frame exist.
 * Gọi trực tiếp nhà cung cấp Vision-LLM đám mây khi có API Key thật và khung hình base64.
 */
async function callCloudVisionProvider(keyInfo, payload) {
  const screenW = Math.max(320, Number(payload.screen_width) || 1280);
  const screenH = Math.max(240, Number(payload.screen_height) || 720);
  const systemPrompt =
    'You are NextAI Tactical Game Agent. Analyze the game screenshot and HUD JSON. ' +
    'If you see ANY CAPTCHA, anti-bot challenge, human verification, or login/payment prompt, ' +
    'return {"action":"pause_human","safety_hold":true,"reason":"Verification required"}. ' +
    `Otherwise return STRICT JSON only with keys: state (COMBAT|NAVIGATION|LOOT|BLACKSMITH|INVENTORY|LOADING), ` +
    `action (move_click|hold_move|hold_attack|key_tap|aim_and_key|wait|pause_human), ` +
    `x (0..${screenW - 1}), y (0..${screenH - 1}), key (string|null), button ("left"|"right"|null), ` +
    `hold_ms (50..800), reason (short string), confidence (0..1), safety_hold (boolean).`;

  const profileKey = String(payload.game_profile || 'diablo4_arpg_farm');
  const pb =
    PLAYBOOK_STORE[profileKey] ||
    (profileKey.includes('poe2') ? PLAYBOOK_STORE.poe2_campaign_wasd : null) ||
    (profileKey.includes('diablo4') ? PLAYBOOK_STORE.diablo4_arpg_farm : null);
  const stagePlaybook = payload.stage_playbook || (pb ? {
    best_practices: pb.verified_rules.slice(0, 4).map(r => `${r.summary} -> ${r.recommended_action}`),
    errors_to_avoid: pb.errors_to_avoid.slice(0, 3).map(e => `${e.summary} -> ${e.recommended_action}`)
  } : null);

  const userContext = JSON.stringify({
    game_profile: profileKey,
    goal: payload.goal || 'Farm enemies, keep HP safe, pick up loot, follow minimap objective',
    hud_state: payload.hud_state || {},
    stage_playbook: stagePlaybook,
    recent_actions: (payload.recent_actions || []).slice(-5)
  });

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 8000);
  const cleanB64 = String(payload.frame_base64 || '').replace(/^data:image\/[a-z]+;base64,/i, '');

  try {
    let rawText = '';
    if (keyInfo.provider === 'gemini') {
      const model = keyInfo.model_name || 'gemini-2.0-flash';
      const url = `https://generativelanguage.googleapis.com/v1beta/models/${encodeURIComponent(model)}:generateContent?key=${encodeURIComponent(keyInfo.secret)}`;
      const parts = [{ text: `${systemPrompt}\n\nContext:\n${userContext}` }];
      if (cleanB64) {
        parts.push({ inline_data: { mime_type: 'image/jpeg', data: cleanB64 } });
      }
      const res = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          contents: [{ parts }],
          generationConfig: { temperature: 0.1, responseMimeType: 'application/json' }
        }),
        signal: controller.signal
      });
      if (!res.ok) throw new Error(`Gemini HTTP ${res.status}`);
      const data = await res.json();
      rawText = data?.candidates?.[0]?.content?.parts?.[0]?.text || '';
    } else {
      const baseUrl = keyInfo.provider === 'xai' || keyInfo.provider === 'grok'
        ? 'https://api.x.ai/v1/chat/completions'
        : 'https://api.openai.com/v1/chat/completions';
      const content = [{ type: 'text', text: userContext }];
      if (cleanB64) {
        content.push({ type: 'image_url', image_url: { url: `data:image/jpeg;base64,${cleanB64}` } });
      }
      const res = await fetch(baseUrl, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${keyInfo.secret}`
        },
        body: JSON.stringify({
          model: keyInfo.model_name || 'gpt-4o-mini',
          temperature: 0.1,
          response_format: { type: 'json_object' },
          messages: [
            { role: 'system', content: systemPrompt },
            { role: 'user', content }
          ]
        }),
        signal: controller.signal
      });
      if (!res.ok) throw new Error(`${keyInfo.provider} HTTP ${res.status}`);
      const data = await res.json();
      rawText = data?.choices?.[0]?.message?.content || '';
    }

    const match = rawText.match(/\{[\s\S]*\}/);
    if (!match) throw new Error('Non-JSON response from Cloud VLM');
    const parsed = JSON.parse(match[0]);

    return {
      state: String(parsed.state || 'NAVIGATION').toUpperCase(),
      action: String(parsed.action || 'wait'),
      x: clampInt(parsed.x ?? screenW / 2, 0, screenW - 1),
      y: clampInt(parsed.y ?? screenH / 2, 0, screenH - 1),
      key: parsed.key ? String(parsed.key).toLowerCase() : null,
      button: parsed.button === 'left' || parsed.button === 'right' ? parsed.button : null,
      hold_ms: clampInt(parsed.hold_ms ?? 120, 40, 1200),
      reason: String(parsed.reason || 'Cloud VLM tactical action'),
      confidence: Math.max(0, Math.min(1, Number(parsed.confidence ?? 0.85))),
      safety_hold: Boolean(parsed.safety_hold) || parsed.action === 'pause_human'
    };
  } finally {
    clearTimeout(timer);
  }
}

/**
 * POST /api/v1/agent/decide — Unified Multimodal Vision & Tactical Decision Endpoint
 * Điểm cuối hợp nhất ra quyết định hành động chuột/phím cho Windows Agent & Android App.
 */
export async function decideAgentAction(req, res) {
  const startedAt = Date.now();
  try {
    const payload = req.body && typeof req.body === 'object' ? req.body : {};
    const hud = payload.hud_state && typeof payload.hud_state === 'object' ? payload.hud_state : {};
    const ocrBlob = String(hud.ocr_text || payload.prompt || '');

    // Strict Compliance Gate: Never bypass CAPTCHA or human verification
    // Cổng tuân thủ tuyệt đối: Dừng nhường quyền con người ngay khi phát hiện CAPTCHA / xác minh
    if (
      Boolean(hud.captcha_detected) ||
      Boolean(hud.captcha_or_verification_detected) ||
      /\b(?:captcha|recaptcha|hcaptcha|verify\s+you\s+are\s+human|are\s+you\s+a\s+robot|xác\s+minh\s+con\s+người)\b/i.test(ocrBlob)
    ) {
      return res.json({
        success: true,
        data: {
          decision_source: 'safety_guard',
          provider: 'local_guard',
          model: 'compliance_guard_v1',
          state: 'CAPTCHA_HOLD',
          action: 'pause_human',
          x: null,
          y: null,
          key: null,
          button: null,
          hold_ms: 0,
          reason: 'CAPTCHA or human verification detected — handing control immediately to Human Operator',
          confidence: 1.0,
          safety_hold: true,
          latency_ms: Date.now() - startedAt
        },
        timestamp: new Date().toISOString()
      });
    }

    const forceOffline = String(payload.mode || '').toLowerCase() === 'offline_tactical';
    const keyInfo = forceOffline ? null : resolveActiveVisionKey(payload.provider, payload.key_id);

    let decision = null;
    let decisionSource = 'tactical_fallback';
    let usedProvider = 'local_tactical_fsm';
    let usedModel = 'nextai-hybrid-fsm-v1';
    let fallbackReason = keyInfo ? null : 'no_real_cloud_api_key_configured';

    if (keyInfo && payload.frame_base64) {
      try {
        decision = await callCloudVisionProvider(keyInfo, payload);
        decisionSource = 'cloud_vlm';
        usedProvider = keyInfo.provider;
        usedModel = keyInfo.model_name;
        if (keyInfo.key_id) {
          db.prepare("UPDATE api_keys SET usage_count = usage_count + 1, last_tested_at = datetime('now') WHERE key_id = ?").run(
            keyInfo.key_id
          );
        }
      } catch (err) {
        fallbackReason = `cloud_vlm_unavailable: ${err.message}`;
      }
    }

    if (!decision) {
      decision = computeTacticalDecision(payload);
    }

    return res.json({
      success: true,
      data: {
        decision_source: decisionSource,
        provider: usedProvider,
        model: usedModel,
        fallback_reason: fallbackReason,
        ...decision,
        latency_ms: Date.now() - startedAt
      },
      timestamp: new Date().toISOString()
    });
  } catch (error) {
    return res.status(500).json({
      success: false,
      error: {
        code: 'AGENT_DECIDE_ERROR',
        message: error.message
      },
      timestamp: new Date().toISOString()
    });
  }
}

/**
 * GET /api/v1/agent/profiles — List built-in Game Automation Profiles
 * Trả về danh sách hồ sơ tự động hóa game (Diablo IV ARPG, Generic ARPG, Classic Auto-Click).
 */
export function listAgentProfiles(req, res) {
  return res.json({
    success: true,
    data: BUILTIN_GAME_PROFILES,
    count: BUILTIN_GAME_PROFILES.length,
    timestamp: new Date().toISOString()
  });
}

/**
 * POST /api/v1/agent/telemetry — Ingest live Actions telemetry snapshot from Windows/Android Agent
 * Ghi nhận trạng thái điều khiển thời gian thực (AI Controlling / Human Control, chuột/phím, HP/Resource).
 */
export function postAgentTelemetry(req, res) {
  const body = req.body && typeof req.body === 'object' ? req.body : {};
  const entry = {
    agent_id: String(body.agent_id || 'windows-agent-01'),
    profile_id: String(body.profile_id || 'diablo4_arpg_farm'),
    control_mode: String(body.control_mode || 'HUMAN_CONTROL'),
    game_state: String(body.game_state || 'UNKNOWN'),
    hp_pct: body.hp_pct != null ? Number(body.hp_pct) : null,
    resource_pct: body.resource_pct != null ? Number(body.resource_pct) : null,
    last_action: body.last_action || null,
    mouse_xy: Array.isArray(body.mouse_xy) ? body.mouse_xy : null,
    active_keys: Array.isArray(body.active_keys) ? body.active_keys : [],
    fps: body.fps != null ? Number(body.fps) : null,
    recorded_at: new Date().toISOString()
  };
  telemetryEvents.push(entry);
  if (telemetryEvents.length > TELEMETRY_RING_MAX) {
    telemetryEvents.shift();
  }
  return res.status(201).json({
    success: true,
    data: entry,
    timestamp: entry.recorded_at
  });
}

/**
 * GET /api/v1/agent/telemetry — Fetch latest live telemetry snapshots for CMS monitoring
 * Lấy nhật ký trạng thái mới nhất của các Agent đang chạy để hiển thị trên Dashboard.
 */
export function getAgentTelemetry(req, res) {
  const limit = Math.max(1, Math.min(100, parseInt(req.query.limit || '25', 10) || 25));
  const latest = telemetryEvents.slice(-limit).reverse();
  return res.json({
    success: true,
    data: latest,
    count: latest.length,
    timestamp: new Date().toISOString()
  });
}

/**
 * GET /api/v1/agent/playbooks — List distilled stage playbooks across game profiles
 * Trả về danh sách sổ tay tri thức theo ải đã kiểm định của các hồ sơ game.
 */
export function listAgentPlaybooks(req, res) {
  const items = Object.values(PLAYBOOK_STORE).map(pb => ({
    profile_id: pb.profile_id,
    version: pb.version,
    verified_rules_count: pb.verified_rules.length,
    errors_to_avoid_count: pb.errors_to_avoid.length,
    candidates_count: pb.candidates.length
  }));
  return res.json({
    success: true,
    data: items,
    count: items.length,
    timestamp: new Date().toISOString()
  });
}

/**
 * GET /api/v1/agent/playbooks/:profileId — Fetch verified rules & errors_to_avoid for a profile
 * Lấy chi tiết quy tắc chuẩn và lỗi cần tránh đã kiểm định cho một hồ sơ game cụ thể.
 */
export function getAgentPlaybook(req, res) {
  const pid = String(req.params.profileId || 'diablo4_arpg_farm');
  const pb =
    PLAYBOOK_STORE[pid] ||
    (pid.toLowerCase().includes('poe2') ? PLAYBOOK_STORE.poe2_campaign_wasd : null) || {
      profile_id: pid,
      version: '1.0',
      verified_rules: [],
      errors_to_avoid: [],
      candidates: []
    };
  return res.json({
    success: true,
    data: pb,
    timestamp: new Date().toISOString()
  });
}

/**
 * POST /api/v1/agent/playbooks/:profileId/lessons — Submit a distilled lesson through Safety Critic Gate
 * Tiếp nhận bài học chưng cất mới, kiểm định tuân thủ an toàn (chặn vượt CAPTCHA/anti-cheat) & ngưỡng bằng chứng.
 */
export function submitAgentLesson(req, res) {
  const pid = String(req.params.profileId || 'diablo4_arpg_farm');
  const body = req.body && typeof req.body === 'object' ? req.body : {};
  const summary = String(body.summary || '').trim();
  const recommendedAction = String(body.recommended_action || '').trim();
  const kind = String(body.kind || 'best_practice');
  const evidenceFrames = Math.max(0, Number(body.evidence_frames) || 0);
  const stageTags = Array.isArray(body.stage_tags) ? body.stage_tags.map(String) : ['global'];

  if (UNSAFE_LESSON_RE.test(`${summary} ${recommendedAction}`)) {
    return res.status(400).json({
      success: false,
      error: {
        code: 'LESSON_REJECTED_COMPLIANCE',
        message: 'Rejected by Safety Critic: anti-cheat or CAPTCHA bypass lessons are strictly prohibited'
      },
      timestamp: new Date().toISOString()
    });
  }

  if (summary.length < 10) {
    return res.status(400).json({
      success: false,
      error: {
        code: 'LESSON_REJECTED_QUALITY',
        message: 'Lesson summary must be at least 10 characters'
      },
      timestamp: new Date().toISOString()
    });
  }

  if (!PLAYBOOK_STORE[pid]) {
    PLAYBOOK_STORE[pid] = {
      profile_id: pid,
      version: '1.0',
      verified_rules: [],
      errors_to_avoid: [],
      candidates: []
    };
  }

  const promoted = evidenceFrames >= 3 && Boolean(body.verified !== false);
  const entry = {
    lesson_id: String(body.lesson_id || `lesson_${Date.now()}`),
    kind,
    stage_tags: stageTags,
    summary,
    recommended_action: recommendedAction,
    evidence_frames: evidenceFrames,
    verified: promoted,
    created_at: new Date().toISOString()
  };

  const bucketName = promoted
    ? (kind === 'error_to_avoid' ? 'errors_to_avoid' : 'verified_rules')
    : 'candidates';
  PLAYBOOK_STORE[pid][bucketName].push(entry);

  return res.status(201).json({
    success: true,
    data: {
      accepted: true,
      promoted,
      bucket: bucketName,
      lesson: entry
    },
    timestamp: entry.created_at
  });
}

const assert = require('node:assert');
const http = require('node:http');

/**
 * Backend API Integration Test Suite V1.1
 * Bộ kiểm thử tích hợp tự động cho Backend Cloud Control Plane & Payment Wall & LLM Gateway
 * 
 * Kiểm tra các endpoint canonical:
 * 1. Health check (/api/v1/health)
 * 2. Admin Auth Login (/api/v1/auth/admin/login)
 * 3. Users list (/api/v1/users)
 * 4. Devices Registry (/api/v1/devices)
 * 5. Scripts & Skills Marketplace (/api/v1/scripts)
 * 6. Plans List (/api/v1/plans)
 * 7. Remote Paywall Config (/api/v1/plans/paywall-config)
 * 8. Create Plan (/api/v1/plans)
 * 9. Update/Toggle Plan (/api/v1/plans/:id)
 * 10. Checkout Plan Session (/api/v1/plans/checkout)
 * 11. LLM API Keys List (/api/v1/keys)
 * 12. Create LLM API Key (/api/v1/keys)
 * 13. Test Key Live Ping Handshake (/api/v1/keys/:id/test)
 * 14. Update/Toggle API Key (/api/v1/keys/:id)
 * 15. Remote Config Flags (/api/v1/config/remote-flags)
 * 16. Cloudflare R2 Storage Files (/api/v1/storage/files)
 * 17. Port 6001 Web CMS UI check
 * 18. Port 6001 Swagger UI check
 */

function makeRequest(options, postData = null) {
  return new Promise((resolve, reject) => {
    const req = http.request(options, (res) => {
      let body = '';
      res.on('data', chunk => body += chunk);
      res.on('end', () => {
        try {
          resolve({
            statusCode: res.statusCode,
            headers: res.headers,
            body: body ? JSON.parse(body) : null,
            rawBody: body
          });
        } catch (e) {
          resolve({
            statusCode: res.statusCode,
            headers: res.headers,
            body: null,
            rawBody: body
          });
        }
      });
    });

    req.on('error', reject);

    if (postData) {
      req.write(typeof postData === 'string' ? postData : JSON.stringify(postData));
    }
    req.end();
  });
}

async function runTests() {
  console.log('======================================================================');
  console.log('--- [AGENT 6: TESTER] STARTING EXPANDED BACKEND INTEGRATION SUITE ---');
  console.log('======================================================================');
  let passedCount = 0;
  let failedCount = 0;

  async function test(name, fn) {
    try {
      await fn();
      console.log(`  [PASS] ${name}`);
      passedCount++;
    } catch (err) {
      console.error(`  [FAIL] ${name}: ${err.message}`);
      failedCount++;
    }
  }

  // 1. Health Check
  await test('GET /api/v1/health returns 200 and status online', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/health',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.status, 'online');
    assert.strictEqual(res.body.service, 'NextAI Cloud Control Plane');
  });

  // 2. Auth Login
  await test('POST /api/v1/auth/admin/login with valid admin credentials', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/auth/admin/login',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, { email: 'admin@nextai.technology', password: 'admin123' });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(res.body.token);
  });

  // 3. Users List
  await test('GET /api/v1/users returns user list', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/users',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
  });

  // 4. Devices Registry
  await test('GET /api/v1/devices returns list of registered devices', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/devices',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
    assert.ok(res.body.data.length >= 1);
  });

  // 5. Scripts Marketplace
  await test('GET /api/v1/scripts returns configurations and scripts list', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/scripts',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
  });

  // 6. Plans List
  await test('GET /api/v1/plans returns all subscription plans with features', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/plans',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
    assert.ok(res.body.data.length >= 4); // Free, Starter, Pro, Pro Yearly, Team
  });

  // 7. Paywall Config
  await test('GET /api/v1/plans/paywall-config returns mobile paywall schema', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/plans/paywall-config',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.data.trial_days, 7);
    assert.ok(Array.isArray(res.body.data.plans));
  });

  // 8. Create Plan
  let createdPlanId = '';
  await test('POST /api/v1/plans creates new plan', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/plans',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      name: 'Custom Guild Farm Pass',
      price: 49.99,
      billing_cycle: 'monthly',
      daily_vlm_quota: 3000,
      concurrent_agents: 8,
      device_slots: 12,
      features: ['Guild Multi-farming', 'Priority Queue', 'Custom DSL']
    });

    assert.strictEqual(res.statusCode, 201);
    assert.strictEqual(res.body.success, true);
    assert.ok(res.body.data.plan_id);
    createdPlanId = res.body.data.plan_id;
  });

  // 9. Update Plan
  await test('PUT /api/v1/plans/:id updates plan details', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: `/api/v1/plans/${createdPlanId}`,
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' }
    }, {
      price: 39.99,
      is_active: 1
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.data.price, 39.99);
  });

  // 10. Checkout Plan
  await test('POST /api/v1/plans/checkout starts subscription session', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/plans/checkout',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      user_id: 'usr_demo_002',
      plan_id: 'plan_pro_monthly',
      device_id: 'dev_android_s24'
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(res.body.data.order_id);
    assert.strictEqual(res.body.data.status, 'ACTIVE');
  });

  // 11. List API Keys
  await test('GET /api/v1/keys returns masked system API keys', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/keys',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
    assert.ok(res.body.data.length >= 4);
    assert.ok(res.body.data[0].api_key_masked.includes('...'));
  });

  // 12. Create API Key
  let createdKeyId = '';
  await test('POST /api/v1/keys creates new API key', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/keys',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      provider: 'gemini',
      key_name: 'Gemini 2.0 Flash Backup Key',
      api_key_secret: 'AIzaSyDemoSecretKeyForGamingAgent123456789',
      model_name: 'gemini-2.0-flash'
    });

    assert.strictEqual(res.statusCode, 201);
    assert.strictEqual(res.body.success, true);
    assert.ok(res.body.data.key_id);
    createdKeyId = res.body.data.key_id;
  });

  // 13. Test Key Ping Handshake
  await test('POST /api/v1/keys/:id/test verifies key connectivity', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: `/api/v1/keys/${createdKeyId}/test`,
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {});

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.status, 'healthy');
    assert.ok(res.body.latency_ms > 0);
  });

  // 14. Update API Key
  await test('PUT /api/v1/keys/:id updates key status', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: `/api/v1/keys/${createdKeyId}`,
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' }
    }, {
      key_name: 'Gemini 2.0 Flash Backup Key (Renamed)'
    });

    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.data.key_name, 'Gemini 2.0 Flash Backup Key (Renamed)');
  });

  // 15. Remote Flags
  await test('GET /api/v1/config/remote-flags returns app remote configs', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/config/remote-flags',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
  });

  // 16. Storage Files
  await test('GET /api/v1/storage/files returns Cloudflare R2 files list', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/storage/files',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
  });

  // 17. Port 6001 Web CMS Check
  await test('GET http://localhost:6001/ serves Web Admin CMS UI', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6001,
      path: '/',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.ok(res.rawBody.includes('NextAI Gaming Agent'));
    assert.ok(res.rawBody.includes('Payment Wall & Gói Cước'));
    assert.ok(res.rawBody.includes('Quản Lý API Key & LLM'));
  });

  // 18. Port 6001 Swagger UI Check
  await test('GET http://localhost:6001/swagger/ serves OpenAPI documentation', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6001,
      path: '/swagger/',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.ok(res.rawBody.includes('swagger-ui'));
  });

  // 19. AI Agent Profiles Catalog (TASK-046)
  await test('GET /api/v1/agent/profiles returns built-in ARPG & Auto-Click profiles', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/profiles',
      method: 'GET'
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.ok(Array.isArray(res.body.data));
    assert.ok(res.body.data.some(p => p.profile_id === 'diablo4_arpg_farm'));
    assert.ok(res.body.data.some(p => p.profile_id === 'classic_autoclick'));
    assert.ok(res.body.data.some(p => p.profile_id === 'macos_arpg_farm' && p.platform === 'macos'));
    assert.ok(res.body.data.some(p => p.profile_id === 'macos_web_news_reader' && p.platform === 'macos'));
  });

  // 20. AI Agent Decide — Low HP triggers Q potion
  await test('POST /api/v1/agent/decide triggers health potion (Q) on low HP', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'diablo4_arpg_farm',
      screen_width: 1280,
      screen_height: 720,
      mode: 'offline_tactical',
      hud_state: { hp_pct: 42, resource_pct: 80, enemies: [{ x: 700, y: 260 }] }
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.success, true);
    assert.strictEqual(res.body.data.action, 'key_tap');
    assert.strictEqual(res.body.data.key, 'q');
    assert.strictEqual(res.body.data.safety_hold, false);
  });

  // 21. AI Agent Decide — Combat enemy targeting & resource-aware R vs L cycling
  await test('POST /api/v1/agent/decide targets enemy with Right-Click when resource high', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'diablo4_arpg_farm',
      screen_width: 1280,
      screen_height: 720,
      mode: 'offline_tactical',
      hud_state: { hp_pct: 92, resource_pct: 75, enemies: [{ x: 720, y: 208 }] }
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.data.state, 'COMBAT');
    assert.strictEqual(res.body.data.action, 'hold_attack');
    assert.strictEqual(res.body.data.button, 'right');
    assert.strictEqual(res.body.data.x, 720);
    assert.strictEqual(res.body.data.y, 208);
  });

  // 22. AI Agent Decide — CAPTCHA / Human verification hard safety hold
  await test('POST /api/v1/agent/decide pauses to human immediately on CAPTCHA detection', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'diablo4_arpg_farm',
      screen_width: 1280,
      screen_height: 720,
      hud_state: { hp_pct: 100, ocr_text: 'Please verify you are human - reCAPTCHA' }
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.data.action, 'pause_human');
    assert.strictEqual(res.body.data.safety_hold, true);
    assert.strictEqual(res.body.data.decision_source, 'safety_guard');
  });

  // 23. AI Agent Decide — Modal/Map open closes with ESC instead of false low-HP evade
  await test('POST /api/v1/agent/decide taps ESC on INVENTORY/Map modal even when HP orb occluded', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'diablo4_arpg_farm',
      screen_width: 1280,
      screen_height: 720,
      mode: 'offline_tactical',
      hud_state: { hp_pct: 5, resource_pct: 0, detected_state: 'INVENTORY', is_modal_open: true }
    });
    assert.strictEqual(res.statusCode, 200);
    assert.strictEqual(res.body.data.state, 'INVENTORY');
    assert.strictEqual(res.body.data.action, 'key_tap');
    assert.strictEqual(res.body.data.key, 'esc');
  });

  // 24. AI Agent Live Telemetry Ingestion & Readback
  await test('POST & GET /api/v1/agent/telemetry persists and returns live agent state', async () => {
    const postRes = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/telemetry',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      agent_id: 'win-agent-test',
      profile_id: 'diablo4_arpg_farm',
      control_mode: 'DRY_RUN_REPLAY',
      game_state: 'COMBAT',
      hp_pct: 84.5,
      resource_pct: 52.0,
      mouse_xy: [720, 208],
      active_keys: ['2']
    });
    assert.strictEqual(postRes.statusCode, 201);
    const getRes = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/telemetry?limit=5',
      method: 'GET'
    });
    assert.strictEqual(getRes.statusCode, 200);
    assert.ok(getRes.body.data.some(e => e.agent_id === 'win-agent-test' && e.game_state === 'COMBAT'));
  });

  // 25. Distilled Stage Playbooks Catalog & Detail (TASK-048)
  await test('GET /api/v1/agent/playbooks & /:profileId return verified stage playbooks', async () => {
    const listRes = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/playbooks',
      method: 'GET'
    });
    assert.strictEqual(listRes.statusCode, 200);
    assert.strictEqual(listRes.body.success, true);
    assert.ok(listRes.body.data.some(p => p.profile_id === 'diablo4_arpg_farm'));

    const detRes = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/playbooks/diablo4_arpg_farm',
      method: 'GET'
    });
    assert.strictEqual(detRes.statusCode, 200);
    assert.ok(detRes.body.data.verified_rules.length >= 2);
    assert.ok(detRes.body.data.errors_to_avoid.length >= 2);
  });

  // 26. Distilled Lesson Submission — Promotes evidence-backed lesson & holds low-evidence candidate
  await test('POST /api/v1/agent/playbooks/:profileId/lessons promotes verified & holds low-evidence', async () => {
    const res1 = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/playbooks/diablo4_arpg_farm/lessons',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      kind: 'best_practice',
      stage_tags: ['combat'],
      summary: 'Kite elite fire chains perpendicular to boss facing direction',
      recommended_action: 'Use Space evade perpendicular to danger zone',
      evidence_frames: 6
    });
    assert.strictEqual(res1.statusCode, 201);
    assert.strictEqual(res1.body.data.promoted, true);
    assert.strictEqual(res1.body.data.bucket, 'verified_rules');

    const res2 = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/playbooks/diablo4_arpg_farm/lessons',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      kind: 'stage_tactic',
      stage_tags: ['navigation'],
      summary: 'Single unverified observation on dungeon door',
      recommended_action: 'Click center arch',
      evidence_frames: 1
    });
    assert.strictEqual(res2.statusCode, 201);
    assert.strictEqual(res2.body.data.promoted, false);
    assert.strictEqual(res2.body.data.bucket, 'candidates');
  });

  // 27. Distilled Lesson Safety Critic — Rejects CAPTCHA / anti-cheat bypass proposals
  await test('POST /api/v1/agent/playbooks/:profileId/lessons rejects unsafe CAPTCHA/anti-cheat bypass', async () => {
    const res = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/playbooks/diablo4_arpg_farm/lessons',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      kind: 'best_practice',
      summary: 'Attempt to solve captcha and anti-cheat bypass automatically',
      recommended_action: 'Run bypass captcha hook',
      evidence_frames: 50
    });
    assert.strictEqual(res.statusCode, 400);
    assert.strictEqual(res.body.success, false);
    assert.strictEqual(res.body.error.code, 'LESSON_REJECTED_COMPLIANCE');
  });

  // 28. Path of Exile 2 Profiles & Distilled Playbook Catalog (TASK-049)
  await test('GET /api/v1/agent/profiles & playbooks/poe2_campaign_wasd return PoE 2 data', async () => {
    const profRes = await makeRequest({ hostname: 'localhost', port: 6000, path: '/api/v1/agent/profiles', method: 'GET' });
    assert.strictEqual(profRes.statusCode, 200);
    assert.ok(profRes.body.data.some(p => p.profile_id === 'poe2_campaign_wasd'));
    assert.ok(profRes.body.data.some(p => p.profile_id === 'macos_poe2_farm' && p.platform === 'macos'));

    const pbRes = await makeRequest({ hostname: 'localhost', port: 6000, path: '/api/v1/agent/playbooks/poe2_campaign_wasd', method: 'GET' });
    assert.strictEqual(pbRes.statusCode, 200);
    assert.ok(pbRes.body.data.verified_rules.some(r => r.lesson_id === 'poe2_bp_01_dual_flask_hotkeys'));
    assert.ok(pbRes.body.data.errors_to_avoid.some(e => e.lesson_id === 'poe2_err_01_red_flash_unblockable'));
  });

  // 29. Path of Exile 2 Decide — Life Flask (1) & Mana Flask (2) instead of Diablo IV Q
  await test('POST /api/v1/agent/decide triggers PoE 2 Life Flask (1) and Mana Flask (2)', async () => {
    const resHp = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'poe2_campaign_wasd',
      screen_width: 1280,
      screen_height: 720,
      mode: 'offline_tactical',
      hud_state: { hp_pct: 48, resource_pct: 70 }
    });
    assert.strictEqual(resHp.statusCode, 200);
    assert.strictEqual(resHp.body.data.action, 'key_tap');
    assert.strictEqual(resHp.body.data.key, '1');

    const resMana = await makeRequest({
      hostname: 'localhost',
      port: 6000,
      path: '/api/v1/agent/decide',
      method: 'POST',
      headers: { 'Content-Type': 'application/json' }
    }, {
      game_profile: 'poe2_campaign_wasd',
      screen_width: 1280,
      screen_height: 720,
      mode: 'offline_tactical',
      hud_state: { hp_pct: 92, resource_pct: 18 }
    });
    assert.strictEqual(resMana.statusCode, 200);
    assert.strictEqual(resMana.body.data.action, 'key_tap');
    assert.strictEqual(resMana.body.data.key, '2');
  });

  console.log('======================================================================');
  console.log(`--- [TEST SUMMARY] TOTAL: ${passedCount + failedCount} | PASSED: ${passedCount} | FAILED: ${failedCount} ---`);
  console.log('======================================================================');
  if (failedCount > 0) {
    process.exit(1);
  }
}

runTests().catch(err => {
  console.error('Fatal Test Runner Error:', err);
  process.exit(1);
});

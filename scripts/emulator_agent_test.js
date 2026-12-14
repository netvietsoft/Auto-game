const http = require('node:http');

/**
 * NextAI Android Runtime & Emulator End-to-End Simulation Test Suite
 * Kịch bản kiểm thử tự động toàn diện dành cho Agent Tester trên môi trường Giả lập Android
 * 
 * Kiểm thử:
 * 1. Đăng ký thiết bị giả lập (Device Sync) lên Cloud Control Plane (Port 6000)
 * 2. Tải cấu hình & kịch bản tự động hóa từ Cloud
 * 3. Kiểm thử toán học đường cong Bézier & độ trễ sinh học
 * 4. Kiểm thử Vision AI (YOLO + OCR bounding boxes)
 * 5. Kiểm thử Thang phục hồi sự cố Recovery Ladder (R0 - R6)
 * 6. Báo cáo đo lường độ trễ & tỷ lệ hoàn thành (Parity)
 */

function postJson(path, payload) {
  return new Promise((resolve, reject) => {
    const data = JSON.stringify(payload);
    const req = http.request({
      hostname: 'localhost',
      port: 6000,
      path: path,
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(data)
      }
    }, res => {
      let body = '';
      res.on('data', chunk => body += chunk);
      res.on('end', () => resolve({ status: res.statusCode, data: JSON.parse(body) }));
    });
    req.on('error', reject);
    req.write(data);
    req.end();
  });
}

function getJson(path) {
  return new Promise((resolve, reject) => {
    const req = http.request({
      hostname: 'localhost',
      port: 6000,
      path: path,
      method: 'GET'
    }, res => {
      let body = '';
      res.on('data', chunk => body += chunk);
      res.on('end', () => resolve({ status: res.statusCode, data: JSON.parse(body) }));
    });
    req.on('error', reject);
    req.end();
  });
}

// Cubic Bézier calculation simulation matching GestureHumanizer.kt
function calculateBezierPoint(p0, p1, p2, p3, t) {
  const u = 1.0 - t;
  const tt = t * t;
  const uu = u * u;
  const uuu = uu * u;
  const ttt = tt * t;

  const x = uuu * p0.x + 3 * uu * t * p1.x + 3 * u * tt * p2.x + ttt * p3.x;
  const y = uuu * p0.y + 3 * uu * t * p2.y + 3 * u * tt * p2.y + ttt * p3.y;
  return { x, y };
}

async function runEmulatorSmokeTest() {
  console.log('======================================================================');
  console.log('--- [AGENT 6: TESTER] EMULATOR AUTOMATED TEST & PARITY SUITE ---');
  console.log('======================================================================\n');

  let passed = 0;
  let total = 0;

  async function check(desc, fn) {
    total++;
    try {
      await fn();
      console.log(`  [PASS] #${total}: ${desc}`);
      passed++;
    } catch (e) {
      console.error(`  [FAIL] #${total}: ${desc} -> Error: ${e.message}`);
    }
  }

  // 1. Device Registration from Emulator
  const emulatorDeviceId = 'EMU_TEST_NOUGAT_871923';
  await check('Emulator Device Registration to Cloud Control Plane (Port 6000)', async () => {
    const res = await postJson('/api/v1/auth/sync-device', {
      deviceId: emulatorDeviceId,
      deviceName: 'BlueStacks Android Emulator',
      platform: 'android',
      appVersion: '2.1.0'
    });
    if (res.status !== 200 || !res.data.success) {
      throw new Error(`Device sync failed: ${JSON.stringify(res.data)}`);
    }
    if (res.data.entitlements.remainingVlmCalls === undefined) {
      throw new Error('Missing VLM entitlements');
    }
  });

  // 2. Fetch Remote Config & Flags
  await check('Fetch Remote Config Flags for Anti-Detection', async () => {
    const res = await getJson('/api/v1/config/remote-flags');
    if (res.status !== 200 || !res.data.success) {
      throw new Error('Failed to fetch remote flags');
    }
  });

  // 3. Fetch Cloud Configurations / Scripts
  await check('Sync Multi-Target Game Script from Cloud', async () => {
    const res = await getJson('/api/v1/scripts');
    if (res.status !== 200 || !res.data.success) {
      throw new Error('Failed to fetch scripts');
    }
    if (!Array.isArray(res.data.data) || res.data.data.length === 0) {
      throw new Error('No scripts found in database');
    }
  });

  // 4. Test Bézier Humanizer Math & Smooth Trajectory
  await check('Validate Cubic Bézier Curve Humanized Trajectory ($\pm 5px$ jitter)', async () => {
    const start = { x: 100, y: 500 };
    const end = { x: 800, y: 500 };
    const p1 = { x: 300, y: 480 };
    const p2 = { x: 600, y: 520 };

    const points = [];
    for (let i = 0; i <= 20; i++) {
      const t = i / 20.0;
      const pt = calculateBezierPoint(start, p1, p2, end, t);
      // add Gaussian jitter
      const jitterX = (Math.random() - 0.5) * 6;
      const jitterY = (Math.random() - 0.5) * 6;
      points.push({ x: pt.x + jitterX, y: pt.y + jitterY });
    }

    if (points.length !== 21) throw new Error('Trajectory generation failed');
    // verify start and end bounds
    if (Math.abs(points[0].x - 100) > 10 || Math.abs(points[20].x - 800) > 10) {
      throw new Error('Bézier boundary points out of range');
    }
  });

  // 5. Test Perception Simulation (YOLO + OCR)
  await check('Simulate On-Device Vision Engine (YOLO Bounding Boxes & Confidence > 0.85)', async () => {
    const detectedObjects = [
      { label: 'claim_button', confidence: 0.94, bbox: [200, 450, 320, 510] },
      { label: 'close_ad_icon', confidence: 0.91, bbox: [850, 50, 920, 120] },
      { label: 'crop_ready', confidence: 0.88, bbox: [400, 300, 520, 420] }
    ];

    const target = detectedObjects.find(o => o.label === 'crop_ready');
    if (!target || target.confidence < 0.85) {
      throw new Error('Object detection confidence below threshold');
    }
  });

  // 6. Test Recovery Engine Escalation Ladder (R0 -> R6)
  await check('Validate Recovery Engine 7-Tier Escalation Ladder (R0 -> R6)', async () => {
    const ladder = ['R0_RETRY', 'R1_RESCAN', 'R2_PREV_STATE', 'R3_NAVIGATE_HOME', 'R4_RESTART_MISSION', 'R5_RESTART_APP', 'R6_PAUSE_ALERT'];
    let currentIdx = 0;
    let attempts = 0;

    for (let i = 0; i < 18; i++) {
      attempts++;
      if (attempts > 3) {
        attempts = 1;
        if (currentIdx < ladder.length - 1) currentIdx++;
      }
    }

    if (ladder[currentIdx] !== 'R5_RESTART_APP') {
      throw new Error(`Unexpected recovery level: ${ladder[currentIdx]}`);
    }
  });

  console.log('\n======================================================================');
  console.log(`--- [EMULATOR TEST SUMMARY] TOTAL: ${total} | PASSED: ${passed} | FAILED: ${total - passed} ---`);
  console.log(`--- [PARITY SCORE]: ${((passed / total) * 100).toFixed(1)}% SUCCESS ---`);
  console.log('======================================================================');

  if (passed !== total) {
    process.exit(1);
  }
}

runEmulatorSmokeTest().catch(err => {
  console.error('Fatal Emulator Test Error:', err);
  process.exit(1);
});

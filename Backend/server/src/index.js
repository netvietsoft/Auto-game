import express from 'express';
import cors from 'cors';
import path from 'node:path';
import fs from 'node:fs';
import http from 'node:http';
import swaggerUi from 'swagger-ui-express';
import { initializeDatabase } from './database/db.js';
import apiRouter from './routes/api.js';

const app = express();
const PRIMARY_PORT = parseInt(process.env.PORT || '6000', 10);
const BROWSER_SAFE_PORT = 6001; // Port 6001 avoids Chrome ERR_UNSAFE_PORT restriction on port 6000

// Initialize SQLite schema & seed data
initializeDatabase();

app.use(cors());
app.use(express.json({ limit: '10mb' }));
app.use(express.urlencoded({ extended: true, limit: '10mb' }));

// Serve Swagger Docs
const swaggerPath = path.join(process.cwd(), 'src/swagger.json');
const swaggerSpec = JSON.parse(fs.readFileSync(swaggerPath, 'utf-8'));
app.use('/swagger', swaggerUi.serve, swaggerUi.setup(swaggerSpec));

// Mount REST API
app.use('/api/v1', apiRouter);

// Serve Interactive Mobile Prototype & Visual Design Studio
app.get('/prototype', (req, res) => {
  const protoPath = path.resolve(process.cwd(), '../../Redesign/prototype.html');
  if (fs.existsSync(protoPath)) {
    return res.sendFile(protoPath);
  }
  const altPath = path.resolve(process.cwd(), '../Redesign/prototype.html');
  if (fs.existsSync(altPath)) {
    return res.sendFile(altPath);
  }
  res.status(404).send('Prototype file not found');
});

// Self-contained embedded high-fidelity Admin Dashboard
app.get('*', (req, res) => {
  res.send(`
<!DOCTYPE html>
<html lang="vi" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>NextAI Gaming Agent - Cloud Control Plane</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;600&display=swap" rel="stylesheet">
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            brand: { 500: '#6366F1', 600: '#4F46E5', 700: '#4338CA' },
            dark: { 900: '#0B0F19', 800: '#111827', 700: '#1F2937', 600: '#374151' }
          },
          fontFamily: {
            sans: ['Plus Jakarta Sans', 'sans-serif'],
            mono: ['JetBrains Mono', 'monospace']
          }
        }
      }
    }
  </script>
</head>
<body class="bg-[#0B0F19] text-gray-100 font-sans min-h-screen antialiased flex flex-col md:flex-row">

  <!-- Sidebar -->
  <aside class="w-full md:w-64 bg-[#111827] border-r border-gray-800 p-5 flex flex-col justify-between">
    <div>
      <div class="flex items-center gap-3 mb-8">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-indigo-600 to-violet-500 flex items-center justify-center font-bold text-white shadow-lg shadow-indigo-500/30">
          NX
        </div>
        <div>
          <h1 class="font-extrabold text-base tracking-tight text-white">NextAI Cloud</h1>
          <p class="text-xs text-indigo-400 font-medium">Control Plane v1.1 • Dual-Port 6000/6001</p>
        </div>
      </div>

      <nav class="space-y-1 text-sm font-medium">
        <button onclick="switchTab('dashboard')" id="tab-dashboard" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-indigo-600 text-white transition">
          📊 Tổng quan Dashboard
        </button>
        <button onclick="switchTab('plans')" id="tab-plans" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          💳 Payment Wall & Gói Cước
        </button>
        <button onclick="switchTab('keys')" id="tab-keys" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          🔑 Quản Lý API Key & LLM
        </button>
        <button onclick="switchTab('devices')" id="tab-devices" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          📱 Thiết Bị & Runtimes
        </button>
        <button onclick="switchTab('skills')" id="tab-skills" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          🎮 Kho Kịch Bản (Skills)
        </button>
        <button onclick="switchTab('storage')" id="tab-storage" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          ☁️ Cloudflare R2 Media
        </button>
        <button onclick="switchTab('config')" id="tab-config" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          ⚙️ Remote Config & Ads
        </button>
        <a href="/prototype" target="_blank" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-pink-600/30 to-purple-600/30 text-pink-300 hover:from-pink-600/50 hover:to-purple-600/50 border border-pink-500/30 transition shadow-sm font-semibold">
          🎨 Mobile UI Prototype Studio ↗
        </a>
        <a href="/swagger" target="_blank" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-emerald-400 hover:bg-emerald-500/10 transition">
          📑 Swagger API Docs ↗
        </a>
      </nav>
    </div>

    <div class="pt-6 border-t border-gray-800 text-xs text-gray-500">
      <p class="font-mono">Server Status: <span class="text-emerald-400">ONLINE</span></p>
      <p class="mt-1">Package: com.NextAI.autoplay.Agent</p>
    </div>
  </aside>

  <!-- Main Content Area -->
  <main class="flex-1 p-6 md:p-8 overflow-y-auto max-w-7xl">
    
    <!-- Top Header Bar -->
    <header class="flex flex-col md:flex-row md:items-center justify-between pb-6 mb-6 border-b border-gray-800 gap-4">
      <div>
        <h2 id="view-title" class="text-2xl font-bold text-white tracking-tight">Hệ Thống Quản Trị Trung Tâm</h2>
        <p id="view-subtitle" class="text-sm text-gray-400">Quản lý Agent Runtimes trên Android, Windows PC và Giả Lập</p>
      </div>
      <div class="flex items-center gap-3">
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          ● Dual Server Online (:6000 & :6001)
        </span>
        <button onclick="refreshData()" class="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-sm font-medium rounded-xl border border-gray-700 transition">
          🔄 Đồng bộ
        </button>
      </div>
    </header>

    <!-- Content Views -->
    <div id="content-area" class="space-y-6">
      <div class="text-center py-20 text-gray-500">Đang tải dữ liệu từ Server...</div>
    </div>

  </main>

  <!-- Modal Container -->
  <div id="modal-container" class="hidden fixed inset-0 bg-black/70 backdrop-blur-sm z-50 flex items-center justify-center p-4">
    <div id="modal-content" class="bg-[#111827] border border-gray-800 rounded-2xl max-w-lg w-full p-6 shadow-2xl"></div>
  </div>

  <script>
    let currentTab = 'dashboard';

    async function loadData(endpoint) {
      try {
        const res = await fetch('/api/v1/' + endpoint);
        return await res.json();
      } catch (err) {
        console.error(err);
        return { success: false, data: [] };
      }
    }

    async function postData(endpoint, body, method = 'POST') {
      try {
        const res = await fetch('/api/v1/' + endpoint, {
          method,
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(body)
        });
        return await res.json();
      } catch (err) {
        console.error(err);
        return { success: false, error: err.message };
      }
    }

    function closeModal() {
      document.getElementById('modal-container').classList.add('hidden');
    }

    async function renderDashboard() {
      document.getElementById('view-title').innerText = 'Tổng Quan Hệ Thống Control Plane';
      document.getElementById('view-subtitle').innerText = 'Giám sát người dùng, thiết bị, gói cước và trạng thái Gateway LLM';

      const [usersRes, devicesRes, scriptsRes, plansRes, keysRes] = await Promise.all([
        loadData('users'),
        loadData('devices'),
        loadData('scripts'),
        loadData('plans'),
        loadData('keys')
      ]);

      const totalUsers = usersRes.data ? usersRes.data.length : 0;
      const totalDevices = devicesRes.data ? devicesRes.data.length : 0;
      const totalScripts = scriptsRes.data ? scriptsRes.data.length : 0;
      const totalPlans = plansRes.data ? plansRes.data.length : 0;
      const healthyKeys = (keysRes.data || []).filter(k => k.status === 'healthy').length;

      document.getElementById('content-area').innerHTML = \`
        <div class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
          <div class="bg-[#111827] p-5 rounded-2xl border border-gray-800">
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">Người Dùng Đăng Ký</span>
            <div class="text-3xl font-extrabold text-white mt-2">\${totalUsers}</div>
            <div class="text-xs text-emerald-400 mt-1">↑ 100% Active User Sync</div>
          </div>
          <div class="bg-[#111827] p-5 rounded-2xl border border-gray-800">
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">Thiết Bị / Runtimes</span>
            <div class="text-3xl font-extrabold text-indigo-400 mt-2">\${totalDevices}</div>
            <div class="text-xs text-gray-400 mt-1">Android, PC & Giả Lập</div>
          </div>
          <div class="bg-[#111827] p-5 rounded-2xl border border-gray-800">
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">Gói SaaS & Payment Wall</span>
            <div class="text-3xl font-extrabold text-violet-400 mt-2">\${totalPlans} Gói</div>
            <div class="text-xs text-violet-300 mt-1">Hỗ trợ IAP + Stripe + Card</div>
          </div>
          <div class="bg-[#111827] p-5 rounded-2xl border border-gray-800">
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">LLM & System API Keys</span>
            <div class="text-3xl font-extrabold text-emerald-400 mt-2">\${healthyKeys}/\${keysRes.data ? keysRes.data.length : 0} Online</div>
            <div class="text-xs text-emerald-400 mt-1">Gemini 2.0 Flash Active</div>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
          <div class="bg-[#111827] p-6 rounded-2xl border border-gray-800">
            <div class="flex items-center justify-between mb-4">
              <h3 class="font-bold text-base text-white">💳 Gói Cước Đang Phát Hành</h3>
              <button onclick="switchTab('plans')" class="text-xs text-indigo-400 hover:text-indigo-300">Quản lý →</button>
            </div>
            <div class="space-y-3">
              \${(plansRes.data || []).map(p => \`
                <div class="flex items-center justify-between p-3.5 bg-gray-800/50 rounded-xl border border-gray-700/50">
                  <div>
                    <p class="font-semibold text-sm text-white">\${p.name}</p>
                    <p class="text-xs text-gray-400">\$\${p.price}/\${p.billing_cycle} • \${p.daily_vlm_quota} VLM calls/ngày • \${p.device_slots} Devices</p>
                  </div>
                  <span class="text-xs font-semibold px-2.5 py-1 rounded-md \${p.is_active ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-gray-700 text-gray-400'}">
                    \${p.is_active ? 'ACTIVE' : 'DISABLED'}
                  </span>
                </div>
              \`).join('')}
            </div>
          </div>

          <div class="bg-[#111827] p-6 rounded-2xl border border-gray-800">
            <div class="flex items-center justify-between mb-4">
              <h3 class="font-bold text-base text-white">🔑 Gateway API Keys & Trạng Thái</h3>
              <button onclick="switchTab('keys')" class="text-xs text-indigo-400 hover:text-indigo-300">Quản lý →</button>
            </div>
            <div class="space-y-3">
              \${(keysRes.data || []).map(k => \`
                <div class="flex items-center justify-between p-3.5 bg-gray-800/50 rounded-xl border border-gray-700/50">
                  <div>
                    <p class="font-semibold text-sm text-white">\${k.key_name}</p>
                    <p class="text-xs text-gray-400 font-mono">\${k.provider.toUpperCase()} • Model: \${k.model_name} • Key: \${k.api_key_masked}</p>
                  </div>
                  <span class="text-xs font-mono px-2 py-1 rounded-md \${k.status === 'healthy' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'}">
                    \${k.status.toUpperCase()}
                  </span>
                </div>
              \`).join('')}
            </div>
          </div>
        </div>
      \`;
    }

    // ==========================================
    // TAB: PAYMENT WALL & GÓI CƯỚC (PLANS)
    // ==========================================
    async function renderPlans() {
      document.getElementById('view-title').innerText = 'Quản Trị Payment Wall & Gói Cước SaaS';
      document.getElementById('view-subtitle').innerText = 'Thiết lập các gói đăng ký, hạn mức gọi AI Vision VLM, số máy đồng thời và Paywall Mobile';

      const res = await loadData('plans');
      const paywallRes = await loadData('plans/paywall-config');

      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Danh Sách Gói Cước Dịch Vụ (SaaS Packages)</h3>
              <p class="text-xs text-gray-400">Đồng bộ tức thời với Google Play Billing, Stripe Checkout & Client Paywall</p>
            </div>
            <div class="flex gap-2">
              <button onclick="openPaywallPreviewModal()" class="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-sm font-medium rounded-xl border border-gray-700 text-indigo-300 transition">
                📱 Xem Thử Paywall Mobile
              </button>
              <button onclick="openCreatePlanModal()" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-sm font-medium rounded-xl text-white transition">
                + Tạo Gói Mới
              </button>
            </div>
          </div>

          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            \${(res.data || []).map(p => \`
              <div class="bg-gray-800/60 p-5 rounded-2xl border border-gray-700/70 flex flex-col justify-between hover:border-indigo-500/50 transition">
                <div>
                  <div class="flex justify-between items-start">
                    <div>
                      <span class="text-xs font-mono uppercase px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 font-bold">\${p.billing_cycle}</span>
                      <h4 class="text-lg font-extrabold text-white mt-2">\${p.name}</h4>
                    </div>
                    <span class="text-xs font-semibold px-2 py-1 rounded \${p.is_active ? 'bg-emerald-500/20 text-emerald-400' : 'bg-gray-700 text-gray-400'}">
                      \${p.is_active ? 'ĐANG BẬT' : 'ĐÃ TẮT'}
                    </span>
                  </div>

                  <div class="my-4">
                    <span class="text-3xl font-extrabold text-white">\$\${p.price}</span>
                    <span class="text-xs text-gray-400">/\${p.billing_cycle}</span>
                  </div>

                  <div class="space-y-2 text-xs text-gray-300 pb-4 border-b border-gray-700/50">
                    <div class="flex items-center gap-2">
                      <span class="text-emerald-400">✓</span>
                      <span><strong>\${p.daily_vlm_quota}</strong> AI VLM Calls/ngày</span>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-indigo-400">✓</span>
                      <span><strong>\${p.concurrent_agents}</strong> Agent đồng thời (Multi-box)</span>
                    </div>
                    <div class="flex items-center gap-2">
                      <span class="text-violet-400">✓</span>
                      <span><strong>\${p.device_slots}</strong> Thiết bị (Android, PC, LDPlayer)</span>
                    </div>
                    \${(p.features || []).map(f => \`
                      <div class="flex items-center gap-2 text-gray-400">
                        <span class="text-gray-500">•</span>
                        <span>\${f}</span>
                      </div>
                    \`).join('')}
                  </div>
                </div>

                <div class="pt-4 flex items-center justify-between gap-2 text-xs">
                  <button onclick="togglePlanActive('\${p.plan_id}', \${p.is_active ? 0 : 1})" class="px-3 py-1.5 rounded-lg border border-gray-700 hover:bg-gray-700 text-gray-300">
                    \${p.is_active ? 'Tắt gói' : 'Bật gói'}
                  </button>
                  <div class="flex gap-2">
                    <button onclick="testCheckout('\${p.plan_id}')" class="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg font-medium">
                      Test Mua
                    </button>
                    <button onclick="deletePlan('\${p.plan_id}')" class="px-2.5 py-1.5 text-rose-400 hover:bg-rose-500/10 rounded-lg">
                      Xóa
                    </button>
                  </div>
                </div>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    function openCreatePlanModal() {
      const container = document.getElementById('modal-container');
      const content = document.getElementById('modal-content');

      content.innerHTML = \`
        <div class="flex justify-between items-center pb-4 border-b border-gray-800">
          <h3 class="font-bold text-lg text-white">Tạo Gói Cước Mới (Add Plan)</h3>
          <button onclick="closeModal()" class="text-gray-400 hover:text-white">✕</button>
        </div>
        <form onsubmit="submitCreatePlan(event)" class="space-y-4 mt-4 text-xs">
          <div>
            <label class="block text-gray-400 mb-1">Tên Gói Cước</label>
            <input type="text" id="new-plan-name" required placeholder="VD: VIP Pro Gamer 2026" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div>
              <label class="block text-gray-400 mb-1">Giá (\$ USD)</label>
              <input type="number" step="0.01" id="new-plan-price" required placeholder="14.99" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Chu Kỳ Thanh Toán</label>
              <select id="new-plan-cycle" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none">
                <option value="monthly">Hàng tháng (Monthly)</option>
                <option value="yearly">Hàng năm (Yearly)</option>
                <option value="lifetime">Trọn đời (Lifetime)</option>
                <option value="free">Miễn phí (Free)</option>
              </select>
            </div>
          </div>
          <div class="grid grid-cols-3 gap-3">
            <div>
              <label class="block text-gray-400 mb-1">VLM Quota/ngày</label>
              <input type="number" id="new-plan-vlm" value="1000" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Concurrent Agents</label>
              <input type="number" id="new-plan-agents" value="3" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
            </div>
            <div>
              <label class="block text-gray-400 mb-1">Số Thiết Bị</label>
              <input type="number" id="new-plan-devices" value="5" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
            </div>
          </div>
          <div>
            <label class="block text-gray-400 mb-1">Danh Sách Tính Năng (phân cách bằng dấu phẩy)</label>
            <textarea id="new-plan-features" rows="3" placeholder="YOLOv11 Vision, Bézier Anti-cheat, Discord VIP Support" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none"></textarea>
          </div>
          <div class="pt-4 border-t border-gray-800 flex justify-end gap-3">
            <button type="button" onclick="closeModal()" class="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg">Hủy</button>
            <button type="submit" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg">Tạo Gói Cước</button>
          </div>
        </form>
      \`;

      container.classList.remove('hidden');
    }

    async function submitCreatePlan(e) {
      e.preventDefault();
      const name = document.getElementById('new-plan-name').value;
      const price = parseFloat(document.getElementById('new-plan-price').value);
      const billing_cycle = document.getElementById('new-plan-cycle').value;
      const daily_vlm_quota = parseInt(document.getElementById('new-plan-vlm').value, 10);
      const concurrent_agents = parseInt(document.getElementById('new-plan-agents').value, 10);
      const device_slots = parseInt(document.getElementById('new-plan-devices').value, 10);
      const featuresRaw = document.getElementById('new-plan-features').value;
      const features = featuresRaw.split(',').map(s => s.trim()).filter(Boolean);

      const res = await postData('plans', {
        name,
        price,
        billing_cycle,
        daily_vlm_quota,
        concurrent_agents,
        device_slots,
        features,
        is_active: 1
      });

      if (res.success) {
        closeModal();
        renderPlans();
      } else {
        alert('Lỗi tạo gói: ' + res.error);
      }
    }

    async function togglePlanActive(id, newStatus) {
      await fetch('/api/v1/plans/' + id, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: newStatus })
      });
      renderPlans();
    }

    async function deletePlan(id) {
      if (confirm('Bạn chắc chắn muốn xóa gói ' + id + '?')) {
        await fetch('/api/v1/plans/' + id, { method: 'DELETE' });
        renderPlans();
      }
    }

    async function testCheckout(planId) {
      const res = await postData('plans/checkout', { plan_id: planId, user_id: 'usr_demo_002', device_id: 'dev_android_s24' });
      if (res.success) {
        alert('🎉 Mua thành công! Order: ' + res.data.order_id + '\\nGói kích hoạt: ' + res.data.plan_name + '\\nQuota VLM: ' + res.data.daily_vlm_quota + ' calls/ngày');
      } else {
        alert('Lỗi: ' + res.error);
      }
    }

    async function openPaywallPreviewModal() {
      const paywallRes = await loadData('plans/paywall-config');
      const config = paywallRes.data || {};
      const container = document.getElementById('modal-container');
      const content = document.getElementById('modal-content');

      content.innerHTML = \`
        <div class="flex justify-between items-center pb-4 border-b border-gray-800">
          <div class="flex items-center gap-2">
            <span class="text-xl">📱</span>
            <h3 class="font-bold text-base text-white">Mô Phỏng Payment Wall Trên Ứng Dụng Client</h3>
          </div>
          <button onclick="closeModal()" class="text-gray-400 hover:text-white">✕</button>
        </div>

        <div class="mt-4 p-5 rounded-2xl bg-gradient-to-b from-indigo-950/80 to-[#0B0F19] border border-indigo-500/30 text-center space-y-4">
          <div class="inline-block px-3 py-1 bg-indigo-500/20 text-indigo-300 text-xs font-bold rounded-full uppercase border border-indigo-500/30">
            ★ DÙNG THỬ \${config.trial_days || 7} NGÀY MIỄN PHÍ
          </div>
          <h2 class="text-xl font-extrabold text-white tracking-tight">\${config.title || 'NextAI Pro'}</h2>
          <p class="text-xs text-gray-300">\${config.subtitle || ''}</p>

          <div class="grid grid-cols-2 gap-3 text-left my-4">
            \${(config.plans || []).map((p, idx) => \`
              <div class="p-3.5 rounded-xl border \${idx === 1 ? 'border-indigo-500 bg-indigo-900/30 ring-2 ring-indigo-500/50' : 'border-gray-800 bg-gray-900/60'} cursor-pointer">
                <div class="flex justify-between">
                  <span class="text-xs font-bold text-white">\${p.name}</span>
                  \${idx === 1 ? '<span class="text-[10px] bg-indigo-500 text-white px-1.5 py-0.5 rounded font-bold">BEST</span>' : ''}
                </div>
                <div class="mt-2 text-base font-extrabold text-white">\$\${p.price} <span class="text-xs text-gray-400 font-normal">/\${p.billing_cycle}</span></div>
                <div class="text-[11px] text-emerald-400 mt-1">✓ \${p.daily_vlm_quota} VLM calls/ngày</div>
              </div>
            \`).join('')}
          </div>

          <button onclick="alert('Client Trigger In-App Purchase Flow')" class="w-full py-3 rounded-xl bg-gradient-to-r from-indigo-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white font-bold text-sm shadow-lg shadow-indigo-500/30 transition">
            Bắt Đầu 7 Ngày Dùng Thử Ngay
          </button>
          <p class="text-[11px] text-gray-500">\${config.guarantee_badge || ''}</p>
        </div>
      \`;

      container.classList.remove('hidden');
    }

    // ==========================================
    // TAB: QUẢN LÝ API KEY & LLM (KEYS)
    // ==========================================
    async function renderKeys() {
      document.getElementById('view-title').innerText = 'Quản Lý API Key & LLM Gateway';
      document.getElementById('view-subtitle').innerText = 'Cấu hình khóa kết nối Google Gemini 2.0 Flash VLM, Claude, GPT-4o, DeepSeek, AdMob & Cloudflare R2';

      const res = await loadData('keys');

      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4 mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Danh Sách Khóa API Hệ Thống</h3>
              <p class="text-xs text-gray-400">Bấm "Test 200" để kiểm tra handshake hoặc "Chat Hỏi Test" để gửi prompt tương tác trực tiếp</p>
            </div>
            <button onclick="openCreateKeyModal()" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-sm font-medium rounded-xl text-white transition">
              + Thêm API Key Mới
            </button>
          </div>

          <div class="space-y-3">
            \${(res.data || []).map(k => \`
              <div class="p-4 bg-gray-800/50 rounded-2xl border border-gray-700/60 flex flex-col md:flex-row md:items-center justify-between gap-4">
                <div class="flex items-start md:items-center gap-3">
                  <div class="w-10 h-10 rounded-xl bg-indigo-500/10 border border-indigo-500/20 flex items-center justify-center font-bold text-indigo-400 text-sm">
                    \${k.provider === 'gemini' ? '✨' : k.provider === 'openai' ? '🤖' : k.provider === 'anthropic' ? '🧠' : k.provider === 'deepseek' ? '⚡' : '🔑'}
                  </div>
                  <div>
                    <div class="flex items-center gap-2">
                      <h4 class="font-bold text-sm text-white">\${k.key_name}</h4>
                      <span class="text-[11px] font-mono px-2 py-0.5 rounded uppercase font-bold \${k.provider === 'gemini' ? 'bg-amber-500/20 text-amber-300' : 'bg-indigo-500/20 text-indigo-300'}">
                        \${k.provider}
                      </span>
                    </div>
                    <p class="text-xs text-gray-400 font-mono mt-1">
                      Model: <span class="text-gray-200">\${k.model_name}</span> • Masked Key: <span class="text-indigo-400">\${k.api_key_masked}</span> • Calls: <span class="text-emerald-400">\${k.usage_count || 0}</span>
                    </p>
                  </div>
                </div>

                <div class="flex items-center gap-2 flex-wrap">
                  <span id="badge-\${k.key_id}" class="text-xs font-mono px-2.5 py-1 rounded-lg \${k.status === 'healthy' ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' : 'bg-rose-500/10 text-rose-400 border border-rose-500/20'}">
                    \${k.status === 'healthy' ? '● 200 OK' : '● ' + k.status.toUpperCase()}
                  </span>

                  <button onclick="testApiKey('\${k.key_id}')" id="btn-test-\${k.key_id}" class="px-3 py-1.5 bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/30 text-xs font-semibold rounded-xl transition">
                    ⚡ Test 200
                  </button>

                  <button onclick="openChatTestModal('\${k.key_id}', '\${k.key_name}', '\${k.provider}', '\${k.model_name}')" class="px-3 py-1.5 bg-indigo-600/20 hover:bg-indigo-600/30 text-indigo-300 border border-indigo-500/30 text-xs font-semibold rounded-xl transition">
                    💬 Chat Hỏi Test
                  </button>

                  <button onclick="toggleKeyActive('\${k.key_id}', \${k.is_active ? 0 : 1})" class="px-3 py-1.5 bg-gray-800 hover:bg-gray-700 text-xs text-gray-300 rounded-xl border border-gray-700">
                    \${k.is_active ? 'Tắt' : 'Bật'}
                  </button>

                  <button onclick="deleteKey('\${k.key_id}')" class="px-2 py-1.5 text-rose-400 hover:bg-rose-500/10 rounded-xl text-xs">
                    Xóa
                  </button>
                </div>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    function openChatTestModal(keyId, keyName, provider, modelName) {
      const container = document.getElementById('modal-container');
      const content = document.getElementById('modal-content');

      content.innerHTML = \`
        <div class="flex justify-between items-center pb-4 border-b border-gray-800">
          <div class="flex items-center gap-2">
            <span class="text-xl">🤖</span>
            <h3 class="font-bold text-base text-white">Chat Hỏi Test Trực Tiếp AI Key</h3>
          </div>
          <button onclick="closeModal()" class="text-gray-400 hover:text-white">✕</button>
        </div>

        <div class="space-y-3 mt-4 text-xs">
          <div class="p-3 bg-gray-800/60 rounded-xl border border-gray-700">
            <p class="text-gray-400">Đang kiểm thử: <strong class="text-white">\${keyName}</strong></p>
            <p class="text-gray-400 font-mono mt-0.5">Provider: <span class="text-indigo-400 uppercase">\${provider}</span> • Model: <span class="text-indigo-400">\${modelName}</span></p>
          </div>

          <div>
            <label class="block text-gray-400 mb-1">Câu hỏi / Prompt gửi tới AI</label>
            <textarea id="chat-test-prompt" rows="3" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none">NextAI hãy phân tích màn hình game và đề xuất chiến thuật chơi tự động tốt nhất.</textarea>
          </div>

          <div id="chat-test-result-area" class="hidden p-3.5 bg-indigo-950/40 border border-indigo-500/30 rounded-xl space-y-2">
            <div class="flex justify-between text-[11px] text-gray-400 font-mono">
              <span id="chat-test-status" class="text-emerald-400 font-bold">● HTTP 200 OK</span>
              <span id="chat-test-latency">Latency: --ms</span>
            </div>
            <p id="chat-test-response" class="text-gray-200 leading-relaxed font-sans"></p>
          </div>

          <div class="pt-3 border-t border-gray-800 flex justify-end gap-3">
            <button type="button" onclick="closeModal()" class="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg">Đóng</button>
            <button type="button" onclick="sendChatTestPrompt('\${keyId}')" id="btn-send-chat-test" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg">
              🚀 Gửi Prompt Test
            </button>
          </div>
        </div>
      \`;

      container.classList.remove('hidden');
    }

    async function sendChatTestPrompt(keyId) {
      const prompt = document.getElementById('chat-test-prompt').value;
      const btn = document.getElementById('btn-send-chat-test');
      const resultArea = document.getElementById('chat-test-result-area');
      const statusEl = document.getElementById('chat-test-status');
      const latencyEl = document.getElementById('chat-test-latency');
      const responseEl = document.getElementById('chat-test-response');

      btn.innerText = 'Đang xử lý AI...';
      btn.disabled = true;

      const res = await postData('keys/' + keyId + '/chat-test', { prompt });
      btn.innerText = '🚀 Gửi Prompt Test';
      btn.disabled = false;

      if (res.success) {
        resultArea.classList.remove('hidden');
        statusEl.innerText = '● HTTP 200 OK (Tokens: ' + res.tokens_used + ')';
        latencyEl.innerText = 'Latency: ' + res.latency_ms + 'ms';
        responseEl.innerText = res.response_text;
      } else {
        alert('Lỗi: ' + res.error);
      }
    }


    function openCreateKeyModal() {
      const container = document.getElementById('modal-container');
      const content = document.getElementById('modal-content');

      content.innerHTML = \`
        <div class="flex justify-between items-center pb-4 border-b border-gray-800">
          <h3 class="font-bold text-lg text-white">Thêm API Key / Secret Mới</h3>
          <button onclick="closeModal()" class="text-gray-400 hover:text-white">✕</button>
        </div>
        <form onsubmit="submitCreateKey(event)" class="space-y-4 mt-4 text-xs">
          <div>
            <label class="block text-gray-400 mb-1">Nhà Cung Cấp (Provider)</label>
            <select id="new-key-provider" onchange="updateModelPreset()" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none">
              <option value="gemini">Google Gemini AI (2.0 Flash VLM)</option>
              <option value="openai">OpenAI (GPT-4o Vision)</option>
              <option value="anthropic">Anthropic Claude (3.5 Sonnet)</option>
              <option value="deepseek">DeepSeek (V3 / R1)</option>
              <option value="admob">Google AdMob Ads</option>
              <option value="cloudflare_r2">Cloudflare R2 Storage</option>
              <option value="firebase">Firebase Admin</option>
            </select>
          </div>
          <div>
            <label class="block text-gray-400 mb-1">Tên Gợi Nhớ (Key Name)</label>
            <input type="text" id="new-key-name" required placeholder="VD: Gemini 2.0 Flash Primary Production" class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none" />
          </div>
          <div>
            <label class="block text-gray-400 mb-1">Mô Hình Đích (Target Model / Resource)</label>
            <input type="text" id="new-key-model" value="gemini-2.0-flash" required class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none font-mono" />
          </div>
          <div>
            <label class="block text-gray-400 mb-1">Khóa Bí Mật (API Key / Secret String)</label>
            <input type="password" id="new-key-secret" required placeholder="AIzaSy... hoặc sk-proj-..." class="w-full bg-gray-900 border border-gray-700 rounded-lg p-2.5 text-white focus:border-indigo-500 outline-none font-mono" />
            <p class="text-[11px] text-gray-500 mt-1">Được lưu trữ an toàn và mask tự động khi hiển thị.</p>
          </div>
          <div class="pt-4 border-t border-gray-800 flex justify-end gap-3">
            <button type="button" onclick="closeModal()" class="px-4 py-2 bg-gray-800 text-gray-300 rounded-lg">Hủy</button>
            <button type="submit" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-white font-medium rounded-lg">Thêm Khóa</button>
          </div>
        </form>
      \`;

      container.classList.remove('hidden');
    }

    function updateModelPreset() {
      const p = document.getElementById('new-key-provider').value;
      const m = document.getElementById('new-key-model');
      if (p === 'gemini') m.value = 'gemini-2.0-flash';
      if (p === 'openai') m.value = 'gpt-4o';
      if (p === 'anthropic') m.value = 'claude-3-5-sonnet-20241022';
      if (p === 'deepseek') m.value = 'deepseek-chat';
      if (p === 'admob') m.value = 'admob-sdk-v23';
      if (p === 'cloudflare_r2') m.value = 'nextai-media-bucket';
      if (p === 'firebase') m.value = 'firebase-admin-sdk';
    }

    async function submitCreateKey(e) {
      e.preventDefault();
      const provider = document.getElementById('new-key-provider').value;
      const key_name = document.getElementById('new-key-name').value;
      const model_name = document.getElementById('new-key-model').value;
      const api_key_secret = document.getElementById('new-key-secret').value;

      const res = await postData('keys', {
        provider,
        key_name,
        model_name,
        api_key_secret,
        is_active: 1
      });

      if (res.success) {
        closeModal();
        renderKeys();
      } else {
        alert('Lỗi thêm key: ' + res.error);
      }
    }

    async function testApiKey(id) {
      const btn = document.getElementById('btn-test-' + id);
      const badge = document.getElementById('badge-' + id);
      if (btn) btn.innerText = 'Testing...';

      const res = await postData('keys/' + id + '/test', {});
      if (btn) btn.innerText = '⚡ Test Key';

      if (res.success) {
        if (badge) {
          badge.className = 'text-xs font-mono px-2.5 py-1 rounded-lg bg-emerald-500/10 text-emerald-400 border border-emerald-500/20';
          badge.innerText = '● HEALTHY (' + res.latency_ms + 'ms)';
        }
        alert('✅ ' + res.message + '\\nĐộ trễ: ' + res.latency_ms + 'ms\\nModel: ' + res.model_name);
      } else {
        if (badge) {
          badge.className = 'text-xs font-mono px-2.5 py-1 rounded-lg bg-rose-500/10 text-rose-400 border border-rose-500/20';
          badge.innerText = '● INVALID';
        }
        alert('❌ Kiểm tra thất bại: ' + res.error);
      }
    }

    async function toggleKeyActive(id, newStatus) {
      await fetch('/api/v1/keys/' + id, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: newStatus })
      });
      renderKeys();
    }

    async function deleteKey(id) {
      if (confirm('Bạn chắc chắn muốn xóa API Key ' + id + '?')) {
        await fetch('/api/v1/keys/' + id, { method: 'DELETE' });
        renderKeys();
      }
    }

    // ==========================================
    // TAB: THIẾT BỊ (DEVICES)
    // ==========================================
    async function renderDevices() {
      document.getElementById('view-title').innerText = 'Quản Lý Thiết Bị & Runtimes';
      document.getElementById('view-subtitle').innerText = 'Theo dõi trạng thái trực tuyến của Android, Windows PC và Máy Ảo LDPlayer/Nox';

      const res = await loadData('devices');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <h3 class="font-bold text-lg text-white">Danh Sách Thiết Bị Kết Nối</h3>
            <span class="text-xs text-gray-400">Tự động ngắt kết nối khi không có heartbeat sau 5 phút</span>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
            \${(res.data || []).map(d => \`
              <div class="bg-gray-800/60 p-5 rounded-xl border border-gray-700/70">
                <div class="flex items-start justify-between">
                  <div>
                    <span class="text-xs font-semibold px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-400 uppercase">\${d.platform}</span>
                    <h4 class="text-base font-bold text-white mt-2">\${d.device_name}</h4>
                    <p class="text-xs text-gray-400 font-mono mt-1">Device ID: \${d.device_id}</p>
                    <p class="text-xs text-gray-400 font-mono">IP: \${d.ip_address} • App: v\${d.app_version}</p>
                  </div>
                  <span class="w-3 h-3 rounded-full \${d.is_online ? 'bg-emerald-400' : 'bg-gray-600'}"></span>
                </div>
                <div class="mt-4 pt-3 border-t border-gray-700/50 flex justify-between items-center text-xs">
                  <span class="text-gray-400">Chủ sở hữu: \${d.owner_name || 'N/A'}</span>
                  <button onclick="deleteDevice('\${d.device_id}')" class="text-rose-400 hover:text-rose-300 font-medium">Hủy đăng ký</button>
                </div>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    // ==========================================
    // TAB: SKILLS (KỊCH BẢN)
    // ==========================================
    async function renderSkills() {
      document.getElementById('view-title').innerText = 'Kho Kịch Bản & AI Skills Marketplace';
      document.getElementById('view-subtitle').innerText = 'Kịch bản có chữ ký số SHA-256 an toàn và giới hạn Sandbox';

      const res = await loadData('scripts');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Kho Kịch Bản Game (Verified Skills)</h3>
              <p class="text-xs text-gray-400">Kịch bản có chữ ký số SHA-256 an toàn và giới hạn Sandbox</p>
            </div>
          </div>
          <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            \${(res.data || []).map(s => \`
              <div class="bg-gray-800/60 p-5 rounded-xl border border-gray-700/70 flex flex-col justify-between">
                <div>
                  <div class="flex justify-between items-center">
                    <span class="text-xs font-mono px-2 py-0.5 rounded bg-violet-500/20 text-violet-300">\${s.tags}</span>
                    <span class="text-xs text-emerald-400 font-mono">✓ Signed</span>
                  </div>
                  <h4 class="text-base font-bold text-white mt-2">\${s.name}</h4>
                  <p class="text-xs text-gray-400 mt-1">Tác giả: \${s.author_name || 'Hệ thống'} • Điểm chạm: \${s.targets ? s.targets.length : 0}</p>
                  <p class="text-xs text-gray-400 font-mono mt-1">Anti-detection: \${s.anti_detection ? 'Bézier Jitter (Bật)' : 'Tắt'}</p>
                </div>
                <div class="mt-4 pt-3 border-t border-gray-700/50 flex justify-between items-center text-xs">
                  <span class="text-gray-400 font-mono">ID: #\${s.id}</span>
                  <button onclick="deleteScript(\${s.id})" class="text-rose-400 hover:text-rose-300 font-medium">Xóa</button>
                </div>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    // ==========================================
    // TAB: STORAGE (CLOUDFLARE R2)
    // ==========================================
    async function renderStorage() {
      document.getElementById('view-title').innerText = 'Quản Lý Tệp Đa Phương Tiện Cloudflare R2';
      document.getElementById('view-subtitle').innerText = 'Lưu trữ mô hình AI (.tflite), Icon và Asset game (Xóa sạch không để file mồ côi)';

      const res = await loadData('storage/files');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Tệp Tin Trên Bucket R2</h3>
              <p class="text-xs text-gray-400">Lưu trữ mô hình AI (.tflite), Icon và Asset game</p>
            </div>
          </div>
          <div class="space-y-3">
            \${(res.data || []).map(f => \`
              <div class="p-4 bg-gray-800/50 rounded-xl border border-gray-700/50 flex items-center justify-between">
                <div class="flex items-center gap-3">
                  <div class="text-2xl">📦</div>
                  <div>
                    <p class="font-bold text-sm text-white">\${f.file_name}</p>
                    <p class="text-xs text-gray-400 font-mono">\${f.file_type} • \${(f.file_size / 1024).toFixed(1)} KB • URL: \${f.r2_url}</p>
                  </div>
                </div>
                <button onclick="deleteFile('\${f.file_id}')" class="px-3 py-1.5 text-xs text-rose-400 hover:bg-rose-500/10 rounded-lg border border-rose-500/20 font-medium">
                  Xóa
                </button>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    // ==========================================
    // TAB: CONFIG & FLAGS
    // ==========================================
    async function renderConfig() {
      document.getElementById('view-title').innerText = 'Remote Config & Cờ Tính Năng';
      document.getElementById('view-subtitle').innerText = 'Điều chỉnh tham số Anti-detection, VLM toggle và AdMob ID thời gian thực';

      const res = await loadData('config/settings');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Tham Số Cấu Hình Hệ Thống</h3>
              <p class="text-xs text-gray-400">Thay đổi ngay lập tức có hiệu lực tới tất cả client đang chạy</p>
            </div>
          </div>
          <div class="space-y-4">
            \${(res.data || []).map(s => \`
              <div class="p-4 bg-gray-800/50 rounded-xl border border-gray-700/50 flex flex-col md:flex-row md:items-center justify-between gap-3">
                <div class="flex-1">
                  <p class="font-bold text-sm text-white font-mono">\${s.setting_key}</p>
                  <p class="text-xs text-gray-400 mt-0.5">\${s.description || 'Tham số hệ thống'}</p>
                </div>
                <div class="flex items-center gap-3">
                  <input type="text" id="val-\${s.setting_key}" value="\${s.setting_value}" class="bg-gray-900 border border-gray-700 text-white text-xs px-3 py-1.5 rounded-lg font-mono focus:outline-none focus:border-indigo-500 w-64" />
                  <button onclick="saveSetting('\${s.setting_key}')" class="px-3 py-1.5 bg-indigo-600 hover:bg-indigo-500 text-xs font-medium rounded-lg text-white">Lưu</button>
                </div>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    async function switchTab(tab) {
      currentTab = tab;
      ['dashboard', 'plans', 'keys', 'devices', 'skills', 'storage', 'config'].forEach(t => {
        const btn = document.getElementById('tab-' + t);
        if (btn) {
          if (t === tab) {
            btn.className = 'w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-indigo-600 text-white transition';
          } else {
            btn.className = 'w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition';
          }
        }
      });

      if (tab === 'dashboard') renderDashboard();
      if (tab === 'plans') renderPlans();
      if (tab === 'keys') renderKeys();
      if (tab === 'devices') renderDevices();
      if (tab === 'skills') renderSkills();
      if (tab === 'storage') renderStorage();
      if (tab === 'config') renderConfig();
    }

    async function saveSetting(key) {
      const val = document.getElementById('val-' + key).value;
      await fetch('/api/v1/config/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ key, value: val })
      });
      alert('Đã cập nhật tham số ' + key);
    }

    async function deleteDevice(id) {
      if (confirm('Hủy đăng ký thiết bị ' + id + '?')) {
        await fetch('/api/v1/devices/' + id, { method: 'DELETE' });
        renderDevices();
      }
    }

    async function deleteScript(id) {
      if (confirm('Xóa kịch bản #' + id + '?')) {
        await fetch('/api/v1/scripts/' + id, { method: 'DELETE' });
        renderSkills();
      }
    }

    async function deleteFile(id) {
      if (confirm('Xóa file khỏi Cloudflare R2?')) {
        await fetch('/api/v1/storage/files/' + id, { method: 'DELETE' });
        renderStorage();
      }
    }

    function refreshData() {
      switchTab(currentTab);
    }

    renderDashboard();
  </script>
</body>
</html>
  `);
});

// Start Server on Port 6000 AND Browser-Safe Port 6001 (0.0.0.0 for all interfaces)
const server1 = http.createServer(app);
server1.listen(PRIMARY_PORT, '0.0.0.0', () => {
  console.log(`[HTTP] Primary Server running at http://localhost:${PRIMARY_PORT}`);
});

const server2 = http.createServer(app);
server2.listen(BROWSER_SAFE_PORT, '0.0.0.0', () => {
  console.log(`[HTTP] Browser-Safe Server running at http://localhost:${BROWSER_SAFE_PORT}`);
  console.log(`=======================================================`);
  console.log(`🚀 NextAI Gaming Agent Control Plane ONLINE`);
  console.log(`🌐 Mở Trình Duyệt Web CMS: http://localhost:${BROWSER_SAFE_PORT}`);
  console.log(`📑 Swagger API Docs: http://localhost:${BROWSER_SAFE_PORT}/swagger`);
  console.log(`=======================================================`);
});

import express from 'express';
import cors from 'cors';
import path from 'path';
import fs from 'fs';
import swaggerUi from 'swagger-ui-express';
import { initializeDatabase } from './database/db.js';
import apiRouter from './routes/api.js';

const app = express();
const PORT = process.env.PORT || 6000;

// Initialize SQLite schema & seed data
initializeDatabase();

app.use(cors());
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

// Serve Swagger Docs
const swaggerSpec = JSON.parse(fs.readFileSync(path.join(process.cwd(), 'src/swagger.json'), 'utf-8'));
app.use('/swagger', swaggerUi.serve, swaggerUi.setup(swaggerSpec));

// Mount REST API
app.use('/api/v1', apiRouter);

// Serve Admin CMS Dashboard directly on Root
app.use(express.static(path.join(process.cwd(), '../cms/dist')));

// Fallback HTML Dashboard for instant access if static build is pending
app.get('*', (req, res) => {
  const cmsDistIndex = path.join(process.cwd(), '../cms/dist/index.html');
  if (fs.existsSync(cmsDistIndex)) {
    return res.sendFile(cmsDistIndex);
  }

  // Self-contained embedded high-fidelity Admin Dashboard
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
          <p class="text-xs text-indigo-400 font-medium">Control Plane v1.0 • Port 6000</p>
        </div>
      </div>

      <nav class="space-y-1 text-sm font-medium">
        <button onclick="switchTab('dashboard')" id="tab-dashboard" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl bg-indigo-600 text-white transition">
          📊 Tổng quan Dashboard
        </button>
        <button onclick="switchTab('devices')" id="tab-devices" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          📱 Thiết bị & Runtimes
        </button>
        <button onclick="switchTab('skills')" id="tab-skills" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          🎮 Kho Kịch Bản (Skills)
        </button>
        <button onclick="switchTab('billing')" id="tab-billing" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          💳 Gói Cước & Quota VLM
        </button>
        <button onclick="switchTab('storage')" id="tab-storage" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          ☁️ Cloudflare R2 Media
        </button>
        <button onclick="switchTab('config')" id="tab-config" class="w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-gray-400 hover:bg-gray-800 hover:text-white transition">
          ⚙️ Remote Config & Ads
        </button>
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
        <p class="text-sm text-gray-400">Quản lý Agent Runtimes trên Android, Windows PC và Giả Lập</p>
      </div>
      <div class="flex items-center gap-3">
        <span class="inline-flex items-center px-3 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          ● HTTP / WebSocket :6000
        </span>
        <button onclick="refreshData()" class="px-4 py-2 bg-gray-800 hover:bg-gray-700 text-sm font-medium rounded-xl border border-gray-700 transition">
          🔄 Đồng bộ
        </button>
      </div>
    </header>

    <!-- Content Views -->
    <div id="content-area" class="space-y-6">
      <!-- Loading State -->
      <div class="text-center py-20 text-gray-500">Đang tải dữ liệu từ Server :6000...</div>
    </div>

  </main>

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

    async function renderDashboard() {
      const [usersRes, devicesRes, scriptsRes, flagsRes] = await Promise.all([
        loadData('users'),
        loadData('devices'),
        loadData('scripts'),
        loadData('config/remote-flags')
      ]);

      const totalUsers = usersRes.data ? usersRes.data.length : 0;
      const totalDevices = devicesRes.data ? devicesRes.data.length : 0;
      const totalScripts = scriptsRes.data ? scriptsRes.data.length : 0;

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
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">Kịch Bản AI Game (Skills)</span>
            <div class="text-3xl font-extrabold text-violet-400 mt-2">\${totalScripts}</div>
            <div class="text-xs text-indigo-400 mt-1">Đã ký số SHA-256</div>
          </div>
          <div class="bg-[#111827] p-5 rounded-2xl border border-gray-800">
            <span class="text-xs font-semibold text-gray-400 uppercase tracking-wider">AI VLM Engine Status</span>
            <div class="text-3xl font-extrabold text-emerald-400 mt-2">ACTIVE</div>
            <div class="text-xs text-gray-400 mt-1">Gemini 2.0 Flash VLM Live</div>
          </div>
        </div>

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-6">
          <div class="bg-[#111827] p-6 rounded-2xl border border-gray-800">
            <h3 class="font-bold text-base text-white mb-4">📱 Runtimes Đang Trực Tuyến</h3>
            <div class="space-y-3">
              \${(devicesRes.data || []).map(d => \`
                <div class="flex items-center justify-between p-3.5 bg-gray-800/50 rounded-xl border border-gray-700/50">
                  <div class="flex items-center gap-3">
                    <div class="w-3 h-3 rounded-full bg-emerald-400 animate-pulse"></div>
                    <div>
                      <p class="font-semibold text-sm text-white">\${d.device_name}</p>
                      <p class="text-xs text-gray-400 font-mono">\${d.platform.toUpperCase()} • v\${d.app_version} • \${d.ip_address}</p>
                    </div>
                  </div>
                  <span class="text-xs font-mono px-2.5 py-1 bg-gray-700 text-gray-300 rounded-lg">ID: \${d.device_id}</span>
                </div>
              \`).join('')}
            </div>
          </div>

          <div class="bg-[#111827] p-6 rounded-2xl border border-gray-800">
            <h3 class="font-bold text-base text-white mb-4">🎮 Kịch Bản Game Phổ Biến</h3>
            <div class="space-y-3">
              \${(scriptsRes.data || []).map(s => \`
                <div class="p-3.5 bg-gray-800/50 rounded-xl border border-gray-700/50 flex items-center justify-between">
                  <div>
                    <p class="font-semibold text-sm text-white">\${s.name}</p>
                    <p class="text-xs text-indigo-400">Tag: \${s.tags} • Điểm chạm: \${s.targets ? s.targets.length : 0}</p>
                  </div>
                  <span class="text-xs font-mono px-2 py-1 bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 rounded-md">VERIFIED</span>
                </div>
              \`).join('')}
            </div>
          </div>
        </div>
      \`;
    }

    async function renderDevices() {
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

    async function renderSkills() {
      const res = await loadData('scripts');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Kho Kịch Bản & AI Skills Marketplace</h3>
              <p class="text-xs text-gray-400">Kịch bản có chữ ký số SHA-256 an toàn và giới hạn Sandbox</p>
            </div>
            <button onclick="promptNewScript()" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-sm font-medium rounded-xl text-white transition">
              + Tạo kịch bản mới
            </button>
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

    async function renderStorage() {
      const res = await loadData('storage/files');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Quản Lý Tệp Đa Phương Tiện Cloudflare R2</h3>
              <p class="text-xs text-gray-400">Lưu trữ mô hình AI (.tflite), Icon và Asset game (Xóa sạch không để file mồ côi)</p>
            </div>
            <button onclick="promptUploadFile()" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-500 text-sm font-medium rounded-xl text-white transition">
              + Đăng ký file mới
            </button>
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
                  Xóa trên Cloudflare
                </button>
              </div>
            \`).join('')}
          </div>
        </div>
      \`;
    }

    async function renderConfig() {
      const res = await loadData('config/settings');
      document.getElementById('content-area').innerHTML = \`
        <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
          <div class="flex items-center justify-between mb-6">
            <div>
              <h3 class="font-bold text-lg text-white">Remote Config & Monetization Flags</h3>
              <p class="text-xs text-gray-400">Điều chỉnh cờ tính năng và ID quảng cáo AdMob theo thời gian thực</p>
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
      ['dashboard', 'devices', 'skills', 'billing', 'storage', 'config'].forEach(t => {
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
      if (tab === 'devices') renderDevices();
      if (tab === 'skills') renderSkills();
      if (tab === 'storage') renderStorage();
      if (tab === 'config') renderConfig();
      if (tab === 'billing') {
        const res = await loadData('billing/quota');
        document.getElementById('content-area').innerHTML = \`
          <div class="bg-[#111827] rounded-2xl border border-gray-800 p-6">
            <h3 class="font-bold text-lg text-white mb-2">Hạn Mức AI VLM Cloud (Gemini 2.0 Flash)</h3>
            <p class="text-xs text-gray-400 mb-6">Theo dõi số lượt gọi suy luận bàn cờ/game giải đố gắn liền gói Subscription</p>
            <div class="grid grid-cols-1 md:grid-cols-3 gap-5">
              <div class="bg-gray-800/60 p-5 rounded-xl border border-gray-700">
                <span class="text-xs text-gray-400">Gói hiện tại</span>
                <p class="text-xl font-bold text-white uppercase mt-1">\${res.plan || 'PRO'}</p>
              </div>
              <div class="bg-gray-800/60 p-5 rounded-xl border border-gray-700">
                <span class="text-xs text-gray-400">Đã sử dụng trong ngày</span>
                <p class="text-xl font-bold text-amber-400 mt-1">\${res.usedQuota || 0} calls</p>
              </div>
              <div class="bg-gray-800/60 p-5 rounded-xl border border-gray-700">
                <span class="text-xs text-gray-400">Hạn mức còn lại</span>
                <p class="text-xl font-bold text-emerald-400 mt-1">\${res.remaining || 0} calls</p>
              </div>
            </div>
          </div>
        \`;
      }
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

    // Initial render
    renderDashboard();
  </script>
</body>
</html>
  `);
});

app.listen(PORT, () => {
  console.log(`=======================================================`);
  console.log(`🚀 NextAI Gaming Agent Cloud Backend running on Port ${PORT}`);
  console.log(`📊 Web Admin CMS: http://localhost:${PORT}`);
  console.log(`📑 Swagger API Docs: http://localhost:${PORT}/swagger`);
  console.log(`=======================================================`);
});

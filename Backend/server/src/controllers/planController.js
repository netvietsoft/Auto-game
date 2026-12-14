import { db } from '../database/db.js';

/**
 * Controller Quản Lý Payment Wall & Gói Cước SaaS
 * SaaS Subscription Plans & Payment Wall Controller
 */

// Lấy danh sách tất cả các gói cước / List all subscription plans
export function listPlans(req, res) {
  try {
    const { active_only } = req.query;
    let query = 'SELECT * FROM plans';
    if (active_only === 'true' || active_only === '1') {
      query += ' WHERE is_active = 1';
    }
    query += ' ORDER BY price ASC';
    
    const rows = db.prepare(query).all();
    const plans = rows.map(r => ({
      ...r,
      is_active: Boolean(r.is_active),
      features: JSON.parse(r.features_json || '[]')
    }));

    res.json({
      success: true,
      data: plans,
      count: plans.length
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Lấy chi tiết gói cước theo ID / Get single plan by ID
export function getPlanById(req, res) {
  try {
    const { id } = req.params;
    const row = db.prepare('SELECT * FROM plans WHERE plan_id = ?').get(id);
    if (!row) {
      return res.status(404).json({ success: false, error: 'Plan not found' });
    }

    res.json({
      success: true,
      data: {
        ...row,
        is_active: Boolean(row.is_active),
        features: JSON.parse(row.features_json || '[]')
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Tạo gói cước mới / Create a new SaaS plan
export function createPlan(req, res) {
  try {
    const {
      plan_id,
      name,
      price,
      currency = 'USD',
      billing_cycle = 'monthly',
      daily_vlm_quota = 500,
      concurrent_agents = 1,
      device_slots = 1,
      features = [],
      is_active = 1
    } = req.body;

    if (!name || price === undefined) {
      return res.status(400).json({ success: false, error: 'Missing required fields: name and price' });
    }

    const finalPlanId = plan_id || ('plan_' + name.toLowerCase().replace(/[^a-z0-9]/g, '_') + '_' + Date.now().toString().slice(-4));
    const featuresJson = Array.isArray(features) ? JSON.stringify(features) : JSON.stringify([features]);

    const stmt = db.prepare(`
      INSERT INTO plans (plan_id, name, price, currency, billing_cycle, daily_vlm_quota, concurrent_agents, device_slots, features_json, is_active)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);

    stmt.run(
      finalPlanId,
      name,
      parseFloat(price),
      currency,
      billing_cycle,
      parseInt(daily_vlm_quota, 10),
      parseInt(concurrent_agents, 10),
      parseInt(device_slots, 10),
      featuresJson,
      is_active ? 1 : 0
    );

    res.status(201).json({
      success: true,
      message: 'Plan created successfully',
      data: {
        plan_id: finalPlanId,
        name,
        price,
        currency,
        billing_cycle,
        daily_vlm_quota,
        concurrent_agents,
        device_slots,
        features: JSON.parse(featuresJson),
        is_active: Boolean(is_active)
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Cập nhật thông tin gói cước / Update plan details or toggle status
export function updatePlan(req, res) {
  try {
    const { id } = req.params;
    const existing = db.prepare('SELECT * FROM plans WHERE plan_id = ?').get(id);
    if (!existing) {
      return res.status(404).json({ success: false, error: 'Plan not found' });
    }

    const {
      name = existing.name,
      price = existing.price,
      currency = existing.currency,
      billing_cycle = existing.billing_cycle,
      daily_vlm_quota = existing.daily_vlm_quota,
      concurrent_agents = existing.concurrent_agents,
      device_slots = existing.device_slots,
      features,
      is_active = existing.is_active
    } = req.body;

    const featuresJson = features !== undefined
      ? (Array.isArray(features) ? JSON.stringify(features) : JSON.stringify([features]))
      : existing.features_json;

    const stmt = db.prepare(`
      UPDATE plans
      SET name = ?, price = ?, currency = ?, billing_cycle = ?, daily_vlm_quota = ?, concurrent_agents = ?, device_slots = ?, features_json = ?, is_active = ?
      WHERE plan_id = ?
    `);

    stmt.run(
      name,
      parseFloat(price),
      currency,
      billing_cycle,
      parseInt(daily_vlm_quota, 10),
      parseInt(concurrent_agents, 10),
      parseInt(device_slots, 10),
      featuresJson,
      is_active ? 1 : 0,
      id
    );

    res.json({
      success: true,
      message: 'Plan updated successfully',
      data: {
        plan_id: id,
        name,
        price,
        currency,
        billing_cycle,
        daily_vlm_quota,
        concurrent_agents,
        device_slots,
        features: JSON.parse(featuresJson),
        is_active: Boolean(is_active)
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Xóa gói cước / Delete plan
export function deletePlan(req, res) {
  try {
    const { id } = req.params;
    const result = db.prepare('DELETE FROM plans WHERE plan_id = ?').run(id);
    if (result.changes === 0) {
      return res.status(404).json({ success: false, error: 'Plan not found' });
    }
    res.json({ success: true, message: `Plan ${id} deleted successfully` });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Lấy toàn bộ cấu hình Payment Wall hoàn chỉnh cho Client / Get Remote Paywall Config
export function getPaywallConfig(req, res) {
  try {
    const plansRows = db.prepare('SELECT * FROM plans WHERE is_active = 1 ORDER BY price ASC').all();
    const plans = plansRows.map(r => ({
      ...r,
      features: JSON.parse(r.features_json || '[]')
    }));

    res.json({
      success: true,
      data: {
        paywall_version: 'v2.1',
        title: 'Mở Khóa Toàn Bộ Sức Mạnh AI Gaming Agent',
        subtitle: 'Tự động hóa thông minh, vượt qua chướng ngại game với Gemini 2.0 Flash VLM & YOLOv11',
        trial_days: 7,
        default_selected_plan: 'plan_pro_monthly',
        show_annual_discount: true,
        annual_discount_percentage: 33,
        plans,
        guarantee_badge: 'Bảo đảm hoàn tiền 100% trong 14 ngày nếu không hài lòng',
        secure_payment_methods: ['Google Play Billing', 'Stripe', 'Credit Card', 'Apple In-App Purchase']
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

// Khởi tạo phiên thanh toán / Checkout Session
export function checkoutPlan(req, res) {
  try {
    const { user_id, plan_id, device_id } = req.body;
    if (!plan_id) {
      return res.status(400).json({ success: false, error: 'plan_id is required' });
    }

    const plan = db.prepare('SELECT * FROM plans WHERE plan_id = ?').get(plan_id);
    if (!plan) {
      return res.status(404).json({ success: false, error: 'Selected plan not found' });
    }

    const orderId = 'ORD_' + Date.now() + '_' + Math.random().toString(36).substring(2, 7).toUpperCase();
    const purchaseToken = 'tok_iap_' + Buffer.from(orderId + plan_id).toString('base64');

    // Cập nhật hoặc thêm vào bảng billing_subscriptions
    db.prepare(`
      INSERT OR REPLACE INTO billing_subscriptions 
      (order_id, user_id, device_id, package_name, product_id, purchase_time, purchase_state, purchase_token, acknowledged, is_active, daily_vlm_quota, used_vlm_quota)
      VALUES (?, ?, ?, ?, ?, ?, 1, ?, 1, 1, ?, 0)
    `).run(
      orderId,
      user_id || 'usr_demo_002',
      device_id || 'dev_android_s24',
      'com.NextAI.autoplay.Agent',
      plan.plan_id,
      Date.now(),
      purchaseToken,
      plan.daily_vlm_quota
    );

    res.json({
      success: true,
      message: 'Checkout successful & subscription activated',
      data: {
        order_id: orderId,
        plan_id: plan.plan_id,
        plan_name: plan.name,
        price: plan.price,
        currency: plan.currency,
        purchase_token: purchaseToken,
        daily_vlm_quota: plan.daily_vlm_quota,
        concurrent_agents: plan.concurrent_agents,
        status: 'ACTIVE'
      }
    });
  } catch (error) {
    res.status(500).json({ success: false, error: error.message });
  }
}

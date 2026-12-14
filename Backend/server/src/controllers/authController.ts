import { Request, Response } from 'express';
import { db } from '../database/db.js';
import jwt from 'jsonwebtoken';

const JWT_SECRET = process.env.JWT_SECRET || 'nextai_gaming_agent_jwt_secret_key_2026';

export const adminLogin = (req: Request, res: Response) => {
  const { email, password } = req.body;
  if (!email || !password) {
    return res.status(400).json({ success: false, message: 'Email and password required' });
  }

  const user = db.prepare('SELECT * FROM users WHERE email = ? AND role = ?').get(email, 'admin') as any;
  if (!user || password !== 'admin123') { // Simple demo auth check
    return res.status(401).json({ success: false, message: 'Invalid admin credentials' });
  }

  const token = jwt.sign({ userId: user.user_id, role: user.role, email: user.email }, JWT_SECRET, { expiresIn: '7d' });
  return res.json({
    success: true,
    token,
    user: {
      userId: user.user_id,
      email: user.email,
      displayName: user.display_name,
      role: user.role
    }
  });
};

export const syncDevice = (req: Request, res: Response) => {
  const { deviceId, deviceName, platform, appVersion } = req.body;
  if (!deviceId || !platform) {
    return res.status(400).json({ success: false, message: 'deviceId and platform required' });
  }

  const ip = req.ip || '127.0.0.1';
  db.prepare(`
    INSERT INTO devices (device_id, user_id, device_name, platform, app_version, ip_address, is_online, last_active)
    VALUES (?, 'usr_demo_002', ?, ?, ?, ?, 1, CURRENT_TIMESTAMP)
    ON CONFLICT(device_id) DO UPDATE SET
      device_name = excluded.device_name,
      app_version = excluded.app_version,
      ip_address = excluded.ip_address,
      is_online = 1,
      last_active = CURRENT_TIMESTAMP
  `).run(deviceId, deviceName || 'Android Device', platform, appVersion || '1.0.0', ip);

  // Check subscription entitlement
  const sub = db.prepare('SELECT * FROM billing_subscriptions WHERE device_id = ? OR user_id = ?').get(deviceId, 'usr_demo_002') as any;
  const isPremium = sub ? Boolean(sub.is_active) : false;

  return res.json({
    success: true,
    message: 'Device synchronized successfully',
    entitlements: {
      isPremium,
      tier: isPremium ? sub.product_id : 'free',
      dailyVlmQuota: sub ? sub.daily_vlm_quota : 10,
      remainingVlmCalls: sub ? (sub.daily_vlm_quota - sub.used_vlm_quota) : 10
    }
  });
};

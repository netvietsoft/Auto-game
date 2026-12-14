import { Request, Response } from 'express';
import { db } from '../database/db.js';

export const listUsers = (req: Request, res: Response) => {
  const users = db.prepare(`
    SELECT u.user_id, u.email, u.display_name, u.role, u.created_at,
           COUNT(DISTINCT d.device_id) as total_devices,
           COUNT(DISTINCT c.id) as total_scripts
    FROM users u
    LEFT JOIN devices d ON u.user_id = d.user_id
    LEFT JOIN configurations c ON u.user_id = c.user_id
    GROUP BY u.user_id
  `).all();
  return res.json({ success: true, data: users });
};

export const createUser = (req: Request, res: Response) => {
  const { email, displayName, role } = req.body;
  if (!email || !displayName) {
    return res.status(400).json({ success: false, message: 'Email and displayName required' });
  }

  const userId = `usr_${Date.now()}`;
  try {
    db.prepare(`
      INSERT INTO users (user_id, email, display_name, password_hash, role)
      VALUES (?, ?, ?, 'default_pass_hash', ?)
    `).run(userId, email, displayName, role || 'user');
    return res.status(201).json({ success: true, userId, message: 'User created' });
  } catch (err: any) {
    return res.status(400).json({ success: false, message: err.message });
  }
};

export const deleteUser = (req: Request, res: Response) => {
  const { id } = req.params;
  db.prepare('DELETE FROM users WHERE user_id = ?').run(id);
  return res.json({ success: true, message: 'User deleted' });
};

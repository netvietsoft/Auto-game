import { Request, Response } from 'express';
import { db } from '../database/db.js';

export const listDevices = (req: Request, res: Response) => {
  const devices = db.prepare(`
    SELECT d.*, u.display_name as owner_name, u.email as owner_email
    FROM devices d
    LEFT JOIN users u ON d.user_id = u.user_id
    ORDER BY d.last_active DESC
  `).all();
  return res.json({ success: true, data: devices });
};

export const deleteDevice = (req: Request, res: Response) => {
  const { id } = req.params;
  db.prepare('DELETE FROM devices WHERE device_id = ?').run(id);
  return res.json({ success: true, message: 'Device deregistered' });
};

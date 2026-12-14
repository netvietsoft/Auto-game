import { Request, Response } from 'express';
import { db } from '../database/db.js';

export const getRemoteFlags = (req: Request, res: Response) => {
  const settings = db.prepare('SELECT setting_key, setting_value, data_type, description FROM app_settings').all();
  const flags: Record<string, any> = {};

  settings.forEach((s: any) => {
    if (s.data_type === 'boolean') {
      flags[s.setting_key] = s.setting_value === 'true';
    } else if (s.data_type === 'integer') {
      flags[s.setting_key] = parseInt(s.setting_value, 10);
    } else {
      flags[s.setting_key] = s.setting_value;
    }
  });

  return res.json({
    success: true,
    serverTime: new Date().toISOString(),
    flags
  });
};

export const updateSetting = (req: Request, res: Response) => {
  const { key, value } = req.body;
  if (!key || value === undefined) {
    return res.status(400).json({ success: false, message: 'key and value required' });
  }

  db.prepare(`
    UPDATE app_settings
    SET setting_value = ?, updated_at = CURRENT_TIMESTAMP
    WHERE setting_key = ?
  `).run(String(value), key);

  return res.json({ success: true, message: `Setting ${key} updated` });
};

export const listSettings = (req: Request, res: Response) => {
  const settings = db.prepare('SELECT * FROM app_settings ORDER BY setting_key ASC').all();
  return res.json({ success: true, data: settings });
};

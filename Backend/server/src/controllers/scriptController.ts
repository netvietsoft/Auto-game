import { Request, Response } from 'express';
import { db } from '../database/db.js';

export const listScripts = (req: Request, res: Response) => {
  const configs = db.prepare(`
    SELECT c.*, u.display_name as author_name,
           (SELECT COUNT(*) FROM targets t WHERE t.configuration_id = c.id) as total_targets
    FROM configurations c
    LEFT JOIN users u ON c.user_id = u.user_id
    ORDER BY c.created_at DESC
  `).all();

  const formatted = configs.map((c: any) => {
    const targets = db.prepare('SELECT * FROM targets WHERE configuration_id = ? ORDER BY target_order ASC').all(c.id);
    return {
      ...c,
      targets,
      digitalSignature: `sig_nextai_sha256_${c.id}_verified`
    };
  });

  return res.json({ success: true, data: formatted });
};

export const createScript = (req: Request, res: Response) => {
  const { name, userId, stopConditionChecked, timeValue, numberOfCycles, antiDetection, isPublic, tags, targets } = req.body;
  if (!name) {
    return res.status(400).json({ success: false, message: 'Script name required' });
  }

  const insertConfig = db.prepare(`
    INSERT INTO configurations (user_id, name, stop_condition_checked, time_value, number_of_cycles, anti_detection, is_public, tags)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
  `);

  const result = insertConfig.run(
    userId || 'usr_demo_002',
    name,
    stopConditionChecked || 0,
    timeValue || 300,
    numberOfCycles || 10,
    antiDetection !== undefined ? (antiDetection ? 1 : 0) : 1,
    isPublic !== undefined ? (isPublic ? 1 : 0) : 1,
    tags || 'Game,Auto'
  );

  const configId = result.lastInsertRowid;

  if (Array.isArray(targets) && targets.length > 0) {
    const insertTarget = db.prepare(`
      INSERT INTO targets (configuration_id, target_order, type, x_pos, y_pos, x_pos1, y_pos1, delay_value, delay_unit, duration)
      VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    `);

    targets.forEach((t: any, idx: number) => {
      insertTarget.run(
        configId,
        t.targetOrder || idx + 1,
        t.type || 0,
        t.xPos || 500,
        t.yPos || 1000,
        t.xPos1 || -1,
        t.yPos1 || -1,
        t.delayValue || 300,
        t.delayUnit || 0,
        t.duration || 0
      );
    });
  }

  return res.status(201).json({ success: true, configId, message: 'Script published to Marketplace' });
};

export const deleteScript = (req: Request, res: Response) => {
  const { id } = req.params;
  db.prepare('DELETE FROM targets WHERE configuration_id = ?').run(id);
  db.prepare('DELETE FROM configurations WHERE id = ?').run(id);
  return res.json({ success: true, message: 'Script deleted' });
};

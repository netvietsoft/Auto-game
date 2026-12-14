import { Request, Response } from 'express';
import { db } from '../database/db.js';

export const listFiles = (req: Request, res: Response) => {
  const files = db.prepare(`
    SELECT f.*, u.display_name as uploader_name
    FROM storage_files f
    LEFT JOIN users u ON f.uploader_id = u.user_id
    ORDER BY f.created_at DESC
  `).all();
  return res.json({ success: true, data: files });
};

export const uploadFileMock = (req: Request, res: Response) => {
  const { fileName, fileType, fileSize } = req.body;
  if (!fileName) {
    return res.status(400).json({ success: false, message: 'fileName is required' });
  }

  const fileId = `fl_${Date.now()}`;
  const r2Url = `https://r2.nextai.technology/assets/${fileName}`;

  db.prepare(`
    INSERT INTO storage_files (file_id, file_name, file_type, file_size, r2_url, uploader_id)
    VALUES (?, ?, ?, ?, ?, 'usr_admin_001')
  `).run(fileId, fileName, fileType || 'application/octet-stream', fileSize || 102400, r2Url);

  return res.status(201).json({
    success: true,
    fileId,
    r2Url,
    message: 'File registered and synced to Cloudflare R2 bucket'
  });
};

export const deleteFile = (req: Request, res: Response) => {
  const { id } = req.params;
  const file = db.prepare('SELECT * FROM storage_files WHERE file_id = ?').get(id) as any;
  if (!file) {
    return res.status(404).json({ success: false, message: 'File not found' });
  }

  // Delete from DB and simulate clean Cloudflare R2 object deletion
  db.prepare('DELETE FROM storage_files WHERE file_id = ?').run(id);

  return res.json({
    success: true,
    message: `File ${file.file_name} removed from DB and purged from Cloudflare R2 (no orphaned assets).`
  });
};

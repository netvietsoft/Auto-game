import { Router } from 'express';
import { adminLogin, syncDevice } from '../controllers/authController.js';
import { listUsers, createUser, deleteUser } from '../controllers/userController.js';
import { listDevices, deleteDevice } from '../controllers/deviceController.js';
import { listScripts, createScript, deleteScript } from '../controllers/scriptController.js';
import { verifyPurchase, getQuota, listSubscriptions } from '../controllers/billingController.js';
import { getRemoteFlags, listSettings, updateSetting } from '../controllers/configController.js';
import { listFiles, uploadFileMock, deleteFile } from '../controllers/storageController.js';

const router = Router();

// Health Check
router.get('/health', (req, res) => {
  res.json({
    status: 'online',
    service: 'NextAI Cloud Control Plane',
    version: '1.0.0',
    port: 6000,
    timestamp: new Date().toISOString()
  });
});

// Auth & Device Sync
router.post('/auth/admin/login', adminLogin);
router.post('/auth/sync-device', syncDevice);

// Users
router.get('/users', listUsers);
router.post('/users', createUser);
router.delete('/users/:id', deleteUser);

// Devices
router.get('/devices', listDevices);
router.delete('/devices/:id', deleteDevice);

// Scripts & Skills Marketplace
router.get('/scripts', listScripts);
router.post('/scripts', createScript);
router.delete('/scripts/:id', deleteScript);

// Billing & Subscription Quotas
router.post('/billing/verify-purchase', verifyPurchase);
router.get('/billing/quota', getQuota);
router.get('/billing/subscriptions', listSubscriptions);

// Remote Config & Flags
router.get('/config/remote-flags', getRemoteFlags);
router.get('/config/settings', listSettings);
router.put('/config/settings', updateSetting);

// Storage & Cloudflare R2 Media
router.get('/storage/files', listFiles);
router.post('/storage/upload', uploadFileMock);
router.delete('/storage/files/:id', deleteFile);

export default router;

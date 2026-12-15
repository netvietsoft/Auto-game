import { Router } from 'express';
import { adminLogin, syncDevice } from '../controllers/authController.js';
import { listUsers, createUser, deleteUser } from '../controllers/userController.js';
import { listDevices, deleteDevice } from '../controllers/deviceController.js';
import { listScripts, createScript, deleteScript } from '../controllers/scriptController.js';
import { verifyPurchase, getQuota, listSubscriptions } from '../controllers/billingController.js';
import { listPlans, getPlanById, createPlan, updatePlan, deletePlan, getPaywallConfig, checkoutPlan } from '../controllers/planController.js';
import { listKeys, getKeyById, createKey, updateKey, deleteKey, testKey, chatTestKey } from '../controllers/keyController.js';
import { getRemoteFlags, listSettings, updateSetting } from '../controllers/configController.js';
import { listFiles, uploadFileMock, deleteFile } from '../controllers/storageController.js';
import {
  decideAgentAction,
  listAgentProfiles,
  postAgentTelemetry,
  getAgentTelemetry,
  listAgentPlaybooks,
  getAgentPlaybook,
  submitAgentLesson
} from '../controllers/agentController.js';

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

// Payment Wall & SaaS Plans Management
router.get('/plans', listPlans);
router.get('/plans/paywall-config', getPaywallConfig);
router.get('/plans/:id', getPlanById);
router.post('/plans', createPlan);
router.put('/plans/:id', updatePlan);
router.delete('/plans/:id', deletePlan);
router.post('/plans/checkout', checkoutPlan);

// LLM Gateway & System API Keys Management
router.get('/keys', listKeys);
router.get('/keys/:id', getKeyById);
router.post('/keys', createKey);
router.put('/keys/:id', updateKey);
router.delete('/keys/:id', deleteKey);
router.post('/keys/:id/test', testKey);
router.post('/keys/:id/chat-test', chatTestKey);


// Remote Config & Flags
router.get('/config/remote-flags', getRemoteFlags);
router.get('/config/settings', listSettings);
router.put('/config/settings', updateSetting);

// Storage & Cloudflare R2 Media
router.get('/storage/files', listFiles);
router.post('/storage/upload', uploadFileMock);
router.delete('/storage/files/:id', deleteFile);

// AI Game Agent Vision, Playbook Distillation & Tactical Decision Gateway (TASK-046/048)
router.post('/agent/decide', decideAgentAction);
router.get('/agent/profiles', listAgentProfiles);
router.post('/agent/telemetry', postAgentTelemetry);
router.get('/agent/telemetry', getAgentTelemetry);
router.get('/agent/playbooks', listAgentPlaybooks);
router.get('/agent/playbooks/:profileId', getAgentPlaybook);
router.post('/agent/playbooks/:profileId/lessons', submitAgentLesson);

export default router;


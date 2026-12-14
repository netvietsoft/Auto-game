const fs = require('fs');

let jadx = fs.readFileSync('decompiled_jadx/resources/res/values/strings.xml', 'utf8');

// Fix crashlytics string name
jadx = jadx.replace('res_0x7f11003b_com_google_firebase_crashlytics_mapping_file_id', 'com.google.firebase.crashlytics.mapping_file_id');

// Replace app names
jadx = jadx.replace('<string name="app_name">Auto Clicker</string>', '<string name="app_name">NextAI AutoPlay Agent</string>');
jadx = jadx.replace('<string name="app_name_emoji">Auto Clicker *</string>', '<string name="app_name_emoji">NextAI AutoPlay Agent 🚀</string>');
jadx = jadx.replace('<string name="app_name_with_paid_status">Auto Clicker * (%s)</string>', '<string name="app_name_with_paid_status">NextAI AutoPlay ⚡ (%s)</string>');

// Remove closing </resources> tag to append extra strings
jadx = jadx.replace('</resources>', '');

const extraStrings = `
    <!-- Navigation Tabs -->
    <string name="tab_home">HOME</string>
    <string name="tab_intro">THE GUIDE</string>
    <string name="tab_premium">PRO VIP</string>
    <string name="tab_settings">SETTINGS</string>

    <!-- AI Mode Cards & Settings -->
    <string name="ai_mode_title">🤖 NEXTAI GAMING AGENT (AI MODE)</string>
    <string name="ai_mode_status">● CLOUD VLM ACTIVE</string>
    <string name="ai_mode_feature_vision">✨ AI Vision: YOLOv11 &amp; ML Kit OCR Screen Perception</string>
    <string name="ai_mode_feature_brain">🧠 Decision Engine: Gemini 2.0 Flash (Port 6000/6001)</string>
    <string name="ai_mode_feature_recovery">⚡ Self-Healing Ladder: R0 (Retry) - R6 (Fail-Safe)</string>
    <string name="ai_mode_btn_enable">🚀 ENABLE AI AUTO GAMING MODE</string>
    <string name="ai_mode_btn_disable">DISABLE AI AGENT MODE</string>
    <string name="ai_mode_settings_title">🤖 AI MODE CONFIGURATION (ON / OFF)</string>
    <string name="ai_mode_settings_status">Status: Enable/Disable AI Vision &amp; Multimodal Game Bot</string>
    <string name="ai_mode_model_title">🧠 Decision AI Models</string>
    <string name="ai_mode_model_desc1">● Gemini 2.0 Flash VLM (54ms Optimal Latency)</string>
    <string name="ai_mode_model_desc2">● YOLOv11 &amp; ML Kit OCR (30 FPS Screen Scanning)</string>
    <string name="ai_mode_server_title">🌐 AI Control Plane Server</string>
    <string name="ai_mode_server_desc">Connection: http://10.0.2.2:6000 / Web CMS: Port 6001 (OK)</string>
    <string name="ai_mode_recovery_title">⚡ Autonomous Failure Recovery</string>
    <string name="ai_mode_recovery_desc">Ladder R0-R6: Auto close ads, dismiss popups, unstuck game</string>

    <!-- Guide / Intro Strings -->
    <string name="guide_ai_title">🤖 THE GUIDE: AI AUTO GAMING MODE</string>
    <string name="guide_ai_subtitle">Activate Autonomous Multimodal Agent to Play Games</string>
    <string name="guide_ai_step1_title">1. 🤖 Floating AI Mode Button:</string>
    <string name="guide_ai_step1_desc">Tap to start AI real-time vision scanning, object detection and HUD key mapping.</string>
    <string name="guide_ai_step2_title">2. Gemini 2.0 Flash VLM &amp; YOLOv11:</string>
    <string name="guide_ai_step2_desc">Real-time reasoning at 54ms latency with automatic drift steering, skill combos and dodges.</string>
    <string name="guide_ai_step3_title">3. Cloud Control Plane Management:</string>
    <string name="guide_ai_step3_desc">Open http://localhost:6001 in browser to verify API keys, test prompts and monitor live metrics.</string>
    <string name="guide_normal_title">👆 THE GUIDE: CLASSIC AUTO CLICK &amp; SWIPE</string>
    <string name="guide_normal_subtitle">How to master floating HUD and macro automation</string>
    <string name="guide_step_play">▶ Play / Pause: Start or pause the automated click/swipe sequence.</string>
    <string name="guide_step_add">➕ Add Target: Add numbered touch points (1), (2), (3)... Drag onto game buttons.</string>
    <string name="guide_step_swipe">⤴ Swipe Path: Create curved or linear swipe motions from Point A to Point B.</string>
    <string name="guide_step_remove">➖ Remove Target: Delete the last added point or swipe track.</string>
    <string name="guide_step_settings">⚙ Settings: Fine-tune click intervals, cycles and anti-ban jitter delays.</string>

    <!-- Premium Tab Strings -->
    <string name="premium_badge">👑 VIP PRO ACCESS</string>
    <string name="premium_headline">Unlock Complete NextAI Gaming Agent Power</string>
    <string name="premium_subheadline">Unlimited AI Vision Perception, Cloud Gemini 2.0 Flash VLM &amp; 100% Ad-Free Experience</string>
    <string name="plan_weekly_title">Weekly Pro</string>
    <string name="plan_weekly_price">$2.99</string>
    <string name="plan_weekly_period">/ 7 days</string>
    <string name="plan_monthly_title">Monthly VIP</string>
    <string name="plan_monthly_price">$9.99</string>
    <string name="plan_monthly_period">/ month</string>
    <string name="plan_monthly_badge">MOST POPULAR 🔥</string>
    <string name="plan_lifetime_title">Lifetime Pro</string>
    <string name="plan_lifetime_price">$39.99</string>
    <string name="plan_lifetime_period">/ forever</string>
    <string name="plan_lifetime_badge">BEST VALUE 💎</string>
    <string name="feature_ai_unlimited">✔ Unlimited AI Vision &amp; YOLOv11 OCR (30 FPS)</string>
    <string name="feature_cloud_vlm">✔ Real-Time Gemini 2.0 Flash Multimodal Tactics</string>
    <string name="feature_no_ads">✔ 100% Ad-Free Clean Interface</string>
    <string name="feature_unlimited_scripts">✔ Unlimited Cloud Macro Config Sync</string>
    <string name="feature_vip_support">✔ 24/7 VIP Priority Tech Support</string>
    <string name="btn_upgrade_now">⚡ UPGRADE TO VIP PRO NOW</string>
    <string name="btn_restore_purchase">Restore Purchase</string>

    <!-- Language Selector Strings -->
    <string name="select_language">Select Language / Chọn ngôn ngữ</string>
    <string name="language_current">Language: English (US)</string>
    <string name="lang_en">English (US)</string>
    <string name="lang_vi">Tiếng Việt (Vietnamese)</string>
    <string name="lang_zh">中文 (Chinese)</string>
    <string name="lang_ja">日本語 (Japanese)</string>
    <string name="lang_ko">한국어 (Korean)</string>
    <string name="lang_es">Español (Spanish)</string>
    <string name="lang_fr">Français (French)</string>
    <string name="lang_de">Deutsch (German)</string>
    <string name="lang_ru">Русский (Russian)</string>
    <string name="lang_pt">Português (Portuguese)</string>
    <string name="lang_in">Bahasa Indonesia (Indonesian)</string>
    <string name="lang_th">ไทย (Thai)</string>
    <string name="lang_ar">العربية (Arabic)</string>
</resources>
`;

fs.writeFileSync('decompiled_apktool/res/values/strings.xml', jadx + extraStrings, 'utf8');
console.log('Successfully generated complete decompiled_apktool/res/values/strings.xml');

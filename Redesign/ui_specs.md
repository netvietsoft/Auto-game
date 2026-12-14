# UI/UX REDESIGN SPECIFICATIONS & DESIGN SYSTEM
**App Target:** Auto Clicker - Automatic Tap (Version 2.3.0)
**Package:** com.truedevelopersstudio.automatictap.autoclicker

---

## 1. Color Palette & Theming Tokens

| Token Name | Hex / Alpha Value | Preview / Usage | Role in UI |
| :--- | :--- | :--- | :--- |
| colorPrimary | #008577 | Teal Primary | App Toolbar, Primary Buttons, Target Pointer Outline |
| colorPrimaryDark | #00574B | Dark Teal | Status Bar, Pressed States |
| colorAccent | #D81B60 | Vivid Magenta | Toggle switch active, Swipe Target End Arrow |
| loating_dark_background| 
gba(0, 0, 0, 0.80) / #CC000000 | Floating Bar Background | Floating Window Controller Background |
| loating_ripple_light | 
gba(255, 255, 255, 0.40) | Button Ripple | Ripple feedback on floating buttons |
| ackground_material_light | #FAFAFA | Neutral Light | Main Activity background |
| surface | #FFFFFF | Card Surface | Settings cards, Configuration dialogs |
| 	ext_primary | #212121 | Dark Text | Headings, menu titles |
| 	ext_secondary | #757575 | Muted Grey | Descriptions, subtitles, units |
| divider | #E0E0E0 | Subtle Line | Section dividers |

---

## 2. Floating Controller Bar Specifications

The floating overlay controller attaches directly to WindowManager with TYPE_APPLICATION_OVERLAY (Android 8.0+) or TYPE_PHONE (Android 7.1-).

### Size Variants (CONTROLLER_BAR_SIZE):
1. **Small (controller_bar_small.xml):**
   - Width: 40dp
   - Action Button Height: 40dp
   - Icon Size: 20dp
   - Padding: 2dp
2. **Medium (controller_bar_medium.xml - Default):**
   - Width: 48dp
   - Action Button Height: 48dp
   - Icon Size: 24dp
   - Padding: 4dp
3. **Large (controller_bar_large.xml):**
   - Width: 56dp
   - Action Button Height: 56dp
   - Icon Size: 30dp
   - Padding: 6dp

### Overlay Buttons Order (Top to Bottom):
1. **Play/Pause Toggle (play_button):** Icon state 0 = Play (▶), State 1 = Pause (❚❚).
2. **Add Click Target (dd_button):** Icon (+) adds a circular target indicator.
3. **Add Swipe Target (dd_swipe_button):** Icon (↔) adds start point + end point + connecting line.
4. **Remove Target (
emove_button):** Icon (-) removes the highest index target.
5. **Settings (settings_button):** Icon (⚙) opens configuration dialog.
6. **Close Overlay (close_button):** Icon (✕) dismisses floating window.
7. **Drag Handle (move_button):** Icon (✥) captures touch coordinates to move overlay.

---

## 3. Screen Hierarchy & UI Component Breakdown

### Screen 1: Dashboard (MainActivity.java / ctivity_main.xml)
- **Header:** Toolbar with App Title (Auto Clicker *) and Overflow Menu (Settings, Share, Rate, Feedback, Privacy, Credits).
- **Single Target Mode Card:**
  - Description & Status indicator.
  - Button: ENABLE (Spawns single target point overlay).
  - Button: SETTINGS (Opens SingleModeSettingsActivity).
- **Multi Target Mode Card:**
  - Description & Status indicator.
  - Button: ENABLE (Opens Config Selection popup dialog_configuration_selection.xml).
  - Button: SETTINGS (Opens MultiModeSettingsActivity).
  - Button: HOW TO USE (Opens MultiModeInstructionsActivity).
  - Button: MANAGE CONFIGURATIONS (Opens ManageConfigurationsActivity).
- **Footer Section:**
  - Remove Ads button (calls PurchaseActivity).
  - Troubleshooting button (calls TroubleshootingActivity).
  - Common Settings button (calls CommonSettingsActivity).
  - App Version label + Xiaomi warning label.
  - Banner Ad Container (dViewContainer).

### Screen 2: Single Target Settings (SingleModeSettingsActivity.java)
- **Interval Section:** Number input + Spinner (Milliseconds / Seconds / Minutes). Default: 300 ms.
- **Stop Condition Panel (panel_stop_condition.xml):**
  - Radio 1: Run indefinitely.
  - Radio 2: Stop after time (hh:mm:ss picker).
  - Radio 3: Stop after number of cycles (N count).
- **Anti-Detection Checkbox:** Randomizes click coordinates within +/- 5px radius.

### Screen 3: Multi Target Configurations Manager (ManageConfigurationsActivity.java)
- **List View of Configurations:**
  - Item: Configuration Name, Target count, Edit Name (pencil icon), Duplicate (copy icon), Delete (trash icon).
- **Top Actions:**
  - Import Configurations (from JSON file via Storage Access Framework).
  - Export Configurations (to JSON file).
  - Create New Configuration.

### Screen 4: Purchase / Remove Ads (PurchaseActivity.java)
- **Benefit List:**
  - Remove all interstitial and banner advertisements.
  - Unlock Pro badge in toolbar title.
- **CTA Button:** One-time payment (Google Play Billing SKU: premium_upgrade).

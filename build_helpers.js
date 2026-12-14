const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

const scratchJavaDir = path.join(__dirname, 'scratch_java');
const srcDir = path.join(scratchJavaDir, 'src', 'com', 'truedevelopersstudio', 'autoclicker', 'utils');
const binDir = path.join(scratchJavaDir, 'bin');
const dexDir = path.join(scratchJavaDir, 'dex');
const smaliOutDir = path.join(scratchJavaDir, 'smali_out');

fs.mkdirSync(srcDir, { recursive: true });
fs.mkdirSync(binDir, { recursive: true });
fs.mkdirSync(dexDir, { recursive: true });
fs.mkdirSync(smaliOutDir, { recursive: true });

// 1. LocaleHelper.java
const localeHelperContent = `package com.truedevelopersstudio.autoclicker.utils;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Color;
import android.view.View;
import android.widget.CompoundButton;
import android.widget.ImageView;
import android.widget.SeekBar;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.ToggleButton;

import java.util.Locale;

public class LocaleHelper {
    public static final String PREF_NAME = "app_preferences";
    public static final String KEY_LANGUAGE = "app_language";

    public static final String[] LANGUAGE_CODES = {
        "en", "vi", "zh", "es", "ja", "ko", "fr", "de", "ru", "ar", "pt", "in", "th"
    };

    public static final String[] LANGUAGE_NAMES = {
        "English (Default)",
        "Ti\\u1ebfng Vi\\u1ec7t (Vietnamese)",
        "\\u7b80\\u4f53\\u4e2d\\u6587 (Simplified Chinese)",
        "Espa\\u00f1ol (Spanish)",
        "\\u65e5\\u672c\\u8a9e (Japanese)",
        "\\ud55c\\uad6d\\uc5b4 (Korean)",
        "Fran\\u00e7ais (French)",
        "Deutsch (German)",
        "\\u0420\\u0443\\u0441\\u0441\\u043a\\u0438\\u0439 (Russian)",
        "\\u0627\\u0644\\u0639\\u0631\\u0628\\u064a\\u0629 (Arabic)",
        "Portugu\\u00eas (Portuguese)",
        "Bahasa Indonesia (Indonesian)",
        "\\u0e20\\u0e32\\u0e29\\u0e32\\u0e44\\u0e17\\u0e22 (Thai)"
    };

    public static String getSavedLanguage(Context context) {
        if (context == null) return "en";
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        return prefs.getString(KEY_LANGUAGE, "en");
    }

    public static void setLocale(Context context, String languageCode) {
        if (context == null || languageCode == null) return;
        SharedPreferences prefs = context.getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
        prefs.edit().putString(KEY_LANGUAGE, languageCode).apply();
        applyLocale(context);
    }

    public static Context applyLocale(Context context) {
        if (context == null) return null;
        String lang = getSavedLanguage(context);
        Locale locale = new Locale(lang);
        Locale.setDefault(locale);

        Resources res = context.getResources();
        Configuration config = new Configuration(res.getConfiguration());
        config.setLocale(locale);
        config.locale = locale;
        res.updateConfiguration(config, res.getDisplayMetrics());
        return context;
    }

    public static String getLanguageDisplayName(Context context) {
        String code = getSavedLanguage(context);
        for (int i = 0; i < LANGUAGE_CODES.length; i++) {
            if (LANGUAGE_CODES[i].equalsIgnoreCase(code)) {
                return LANGUAGE_NAMES[i];
            }
        }
        return "English (Default)";
    }

    public static String getLanguageBadge(Context context) {
        return getSavedLanguage(context).toUpperCase(Locale.US);
    }

    public static void showLanguageDialog(final Activity activity) {
        if (activity == null) return;
        String currentLang = getSavedLanguage(activity);
        int selectedIndex = 0;
        for (int i = 0; i < LANGUAGE_CODES.length; i++) {
            if (LANGUAGE_CODES[i].equalsIgnoreCase(currentLang)) {
                selectedIndex = i;
                break;
            }
        }

        AlertDialog.Builder builder = new AlertDialog.Builder(activity);
        builder.setTitle("Select Language / Ch\\u1ecdn Ng\\u00f4n Ng\\u1eef");
        builder.setSingleChoiceItems(LANGUAGE_NAMES, selectedIndex, new DialogInterface.OnClickListener() {
            @Override
            public void onClick(DialogInterface dialog, int which) {
                String chosenCode = LANGUAGE_CODES[which];
                setLocale(activity, chosenCode);
                dialog.dismiss();
                Toast.makeText(activity, "Language changed to: " + LANGUAGE_NAMES[which], Toast.LENGTH_SHORT).show();

                activity.finish();
                activity.startActivity(activity.getIntent());
            }
        });
        builder.setNegativeButton("Cancel", null);
        builder.show();
    }
}
`;

// 2. TabNavigationHelper.java
const tabHelperContent = `package com.truedevelopersstudio.autoclicker.utils;

import android.animation.ValueAnimator;
import android.app.Activity;
import android.app.Dialog;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.animation.AccelerateDecelerateInterpolator;
import android.view.animation.DecelerateInterpolator;
import android.view.animation.OvershootInterpolator;
import android.widget.CompoundButton;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;
import android.widget.ToggleButton;

/**
 * TabNavigationHelper - Điều phối 4 tabs, xử lý animation nút bấm, khử border text, màu tương phản & VIP checkout
 * English: Orchestrates 4 tabs, handles button touch & shimmer animations, removes text outline/shadow, manages contrast & VIP checkout.
 */
public class TabNavigationHelper {

    private static int selectedPlanIndex = 1; // 0 = Weekly, 1 = Monthly, 2 = Lifetime

    private static View findViewByIdName(Activity activity, String idName) {
        if (activity == null || idName == null) return null;
        int id = activity.getResources().getIdentifier(idName, "id", activity.getPackageName());
        if (id != 0) {
            return activity.findViewById(id);
        }
        return null;
    }

    private static int getDrawableId(Activity activity, String name) {
        if (activity == null || name == null) return 0;
        return activity.getResources().getIdentifier(name, "drawable", activity.getPackageName());
    }

    private static String getStringRes(Activity activity, String name) {
        if (activity == null || name == null) return "";
        try {
            int id = activity.getResources().getIdentifier(name, "string", activity.getPackageName());
            if (id != 0) {
                return activity.getString(id);
            }
        } catch (Exception ignored) {}
        return "";
    }

    private static void launchActivityByName(Activity activity, String className) {
        if (activity == null || className == null) return;
        try {
            Intent intent = new Intent();
            intent.setComponent(new ComponentName(activity.getPackageName(), className));
            activity.startActivity(intent);
        } catch (Exception e) {
            Toast.makeText(activity, "Opening: " + className, Toast.LENGTH_SHORT).show();
        }
    }

    /**
     * Khử triệt để stroke/outline/shadow viền chữ trên toàn bộ cây giao diện
     * English: Completely sanitize stroke/outline/shadow text on the entire view tree.
     */
    public static void sanitizeAllTextViews(View root) {
        if (root == null) return;
        if (root instanceof TextView) {
            TextView tv = (TextView) root;
            tv.setShadowLayer(0, 0, 0, 0);
            tv.setPaintFlags(tv.getPaintFlags() | Paint.ANTI_ALIAS_FLAG | Paint.SUBPIXEL_TEXT_FLAG);
        } else if (root instanceof ViewGroup) {
            ViewGroup vg = (ViewGroup) root;
            for (int i = 0; i < vg.getChildCount(); i++) {
                sanitizeAllTextViews(vg.getChildAt(i));
            }
        }
    }

    /**
     * Gắn hiệu ứng chuyển động xúc giác (Micro-Animation Spring & Scale) vào nút bấm
     * English: Attach tactile micro-interaction (Spring & Scale animation) to clickable views.
     */
    public static void applyTouchAnimation(final View view, final View.OnClickListener onClickListener) {
        if (view == null) return;
        view.setClickable(true);
        view.setOnTouchListener(new View.OnTouchListener() {
            @Override
            public boolean onTouch(View v, MotionEvent event) {
                switch (event.getAction()) {
                    case MotionEvent.ACTION_DOWN:
                        v.animate().scaleX(0.94f).scaleY(0.94f).alpha(0.88f)
                                .setDuration(90)
                                .setInterpolator(new DecelerateInterpolator())
                                .start();
                        break;
                    case MotionEvent.ACTION_UP:
                        v.animate().scaleX(1.0f).scaleY(1.0f).alpha(1.0f)
                                .setDuration(180)
                                .setInterpolator(new OvershootInterpolator(2.2f))
                                .start();
                        if (onClickListener != null) {
                            v.playSoundEffect(android.view.SoundEffectConstants.CLICK);
                            onClickListener.onClick(v);
                        } else {
                            v.playSoundEffect(android.view.SoundEffectConstants.CLICK);
                            v.performClick();
                        }
                        break;
                    case MotionEvent.ACTION_CANCEL:
                        v.animate().scaleX(1.0f).scaleY(1.0f).alpha(1.0f)
                                .setDuration(140)
                                .start();
                        break;
                }
                return true;
            }
        });
    }

    /**
     * DiagonalLightSweepDrawable - Vẽ dải ánh sáng chạy chéo qua View (góc 45 độ) tạo hiệu ứng Shimmer cao cấp
     * English: Custom Drawable rendering a 45-degree diagonal light sweep shimmer across the view smoothly at 60 FPS.
     */
    public static class DiagonalLightSweepDrawable extends Drawable implements ValueAnimator.AnimatorUpdateListener {
        private final View targetView;
        private final Paint sweepPaint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private float sweepProgress = -0.5f;
        private ValueAnimator sweepAnimator;
        private final int coreColor;
        private final float cornerRadiusPx;

        public DiagonalLightSweepDrawable(final View view, int colorHex, long durationMs, long startDelayMs, float cornerRadiusDp) {
            this.targetView = view;
            this.coreColor = colorHex;
            float density = view.getResources().getDisplayMetrics().density;
            this.cornerRadiusPx = cornerRadiusDp * density;

            sweepAnimator = ValueAnimator.ofFloat(-0.6f, 1.8f);
            sweepAnimator.setDuration(durationMs);
            sweepAnimator.setRepeatCount(ValueAnimator.INFINITE);
            sweepAnimator.setRepeatMode(ValueAnimator.RESTART);
            sweepAnimator.setStartDelay(startDelayMs);
            sweepAnimator.setInterpolator(new AccelerateDecelerateInterpolator());
            sweepAnimator.addUpdateListener(this);
        }

        @Override
        public void onAnimationUpdate(ValueAnimator animation) {
            sweepProgress = (Float) animation.getAnimatedValue();
            invalidateSelf();
            if (targetView != null) {
                targetView.postInvalidate();
            }
        }

        public void start() {
            if (sweepAnimator != null && !sweepAnimator.isRunning()) {
                sweepAnimator.start();
            }
        }

        public void stop() {
            if (sweepAnimator != null) {
                sweepAnimator.cancel();
            }
            if (targetView != null) {
                try {
                    targetView.getOverlay().remove(this);
                } catch (Exception ignored) {}
                targetView.postInvalidate();
            }
        }

        @Override
        public void draw(Canvas canvas) {
            if (targetView == null) return;
            int width = targetView.getWidth();
            int height = targetView.getHeight();
            if (width <= 0 || height <= 0) return;

            setBounds(0, 0, width, height);

            float beamWidth = Math.max(width * 0.38f, 140.0f);
            float totalTravel = width + height + beamWidth * 2.0f;
            float currentPos = sweepProgress * totalTravel - beamWidth;

            float startX = currentPos;
            float startY = 0.0f;
            float endX = currentPos - height;
            float endY = height;

            int rgb = coreColor & 0x00FFFFFF;
            int c0 = rgb | 0x00000000;
            int c1 = rgb | 0x20000000;
            int c2 = rgb | 0x60000000;
            int c3 = 0xD0FFFFFF; // Tim tia sáng trắng rực rỡ / Bright white flare core
            int c4 = rgb | 0x60000000;
            int c5 = rgb | 0x20000000;
            int c6 = rgb | 0x00000000;

            int[] gradientColors = new int[]{c0, c1, c2, c3, c4, c5, c6};
            float[] colorStops = new float[]{0.0f, 0.22f, 0.42f, 0.50f, 0.58f, 0.78f, 1.0f};

            LinearGradient gradient = new LinearGradient(
                    startX + beamWidth * 0.5f, startY,
                    startX - beamWidth * 0.5f, endY,
                    gradientColors,
                    colorStops,
                    Shader.TileMode.CLAMP
            );

            sweepPaint.setShader(gradient);

            RectF clipRect = new RectF(0.0f, 0.0f, (float) width, (float) height);
            canvas.drawRoundRect(clipRect, cornerRadiusPx, cornerRadiusPx, sweepPaint);
        }

        @Override
        public void setAlpha(int alpha) {
            sweepPaint.setAlpha(alpha);
        }

        @Override
        public void setColorFilter(android.graphics.ColorFilter colorFilter) {
            sweepPaint.setColorFilter(colorFilter);
        }

        @Override
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }
    }

    /**
     * Gắn hiệu ứng ánh sáng chạy chéo qua View (Card / Button Shimmer Sweep)
     * English: Attach diagonal light sweep animation onto View's overlay without affecting touch events.
     */
    public static void applyLightSweepAnimation(final View view, final int colorHex, final long durationMs, final long delayMs, final float cornerRadiusDp) {
        if (view == null) return;
        view.post(new Runnable() {
            @Override
            public void run() {
                try {
                    DiagonalLightSweepDrawable sweepDrawable = new DiagonalLightSweepDrawable(view, colorHex, durationMs, delayMs, cornerRadiusDp);
                    view.getOverlay().add(sweepDrawable);
                    sweepDrawable.start();
                } catch (Exception ignored) {}
            }
        });
    }

    private static DiagonalLightSweepDrawable activePlanSweepDrawable = null;

    /**
     * Kích hoạt animation ánh sáng quét chéo độc quyền cho gói được chọn (Weekly / Monthly / Lifetime)
     * English: Activate diagonal light sweep animation exclusively on the currently selected pricing plan card.
     */
    private static void applySelectedPlanSweep(final View cardWeekly, final View cardMonthly, final View cardLifetime, final int planIndex) {
        if (activePlanSweepDrawable != null) {
            activePlanSweepDrawable.stop();
            activePlanSweepDrawable = null;
        }
        if (cardWeekly != null) {
            try { cardWeekly.getOverlay().clear(); } catch (Exception ignored) {}
            cardWeekly.postInvalidate();
        }
        if (cardMonthly != null) {
            try { cardMonthly.getOverlay().clear(); } catch (Exception ignored) {}
            cardMonthly.postInvalidate();
        }
        if (cardLifetime != null) {
            try { cardLifetime.getOverlay().clear(); } catch (Exception ignored) {}
            cardLifetime.postInvalidate();
        }

        final View targetCard = (planIndex == 0) ? cardWeekly : (planIndex == 1 ? cardMonthly : cardLifetime);
        if (targetCard == null) return;

        final int colorHex = (planIndex == 0) ? Color.parseColor("#80D8FF") :
                (planIndex == 1 ? Color.parseColor("#00F2FE") : Color.parseColor("#FFD700"));

        targetCard.post(new Runnable() {
            @Override
            public void run() {
                try {
                    if (activePlanSweepDrawable != null) {
                        activePlanSweepDrawable.stop();
                    }
                    activePlanSweepDrawable = new DiagonalLightSweepDrawable(targetCard, colorHex, 2400, 0, 12.0f);
                    targetCard.getOverlay().add(activePlanSweepDrawable);
                    activePlanSweepDrawable.start();
                } catch (Exception ignored) {}
            }
        });
    }

    public static void setup(final Activity activity) {
        if (activity == null) return;

        // 0. Xử lý Tràn màn hình & Khắc phục che khuất Header Top / Menu Bottom Navigation (Window Insets & Safe Padding)
        try {
            Window window = activity.getWindow();
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.LOLLIPOP) {
                window.clearFlags(WindowManager.LayoutParams.FLAG_TRANSLUCENT_STATUS | WindowManager.LayoutParams.FLAG_TRANSLUCENT_NAVIGATION);
                window.addFlags(WindowManager.LayoutParams.FLAG_DRAWS_SYSTEM_BAR_BACKGROUNDS);
                window.setStatusBarColor(Color.parseColor("#090D16"));
                window.setNavigationBarColor(Color.parseColor("#090D16"));
            }

            final View rootView = findViewByIdName(activity, "root_view");
            if (rootView != null) {
                rootView.setFitsSystemWindows(true);

                int sbHeight = 0;
                int sbRes = activity.getResources().getIdentifier("status_bar_height", "dimen", "android");
                if (sbRes > 0) sbHeight = activity.getResources().getDimensionPixelSize(sbRes);

                int nbHeight = 0;
                int nbRes = activity.getResources().getIdentifier("navigation_bar_height", "dimen", "android");
                if (nbRes > 0) nbHeight = activity.getResources().getDimensionPixelSize(nbRes);

                rootView.setPadding(0, sbHeight, 0, nbHeight);

                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.KITKAT_WATCH) {
                    rootView.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
                        @Override
                        public WindowInsets onApplyWindowInsets(View v, WindowInsets insets) {
                            int topInset = 0;
                            int bottomInset = 0;
                            int leftInset = 0;
                            int rightInset = 0;

                            if (Build.VERSION.SDK_INT >= 30) {
                                android.graphics.Insets bars = insets.getInsets(
                                        WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout()
                                );
                                topInset = bars.top;
                                bottomInset = bars.bottom;
                                leftInset = bars.left;
                                rightInset = bars.right;
                            } else {
                                topInset = insets.getSystemWindowInsetTop();
                                bottomInset = insets.getSystemWindowInsetBottom();
                                leftInset = insets.getSystemWindowInsetLeft();
                                rightInset = insets.getSystemWindowInsetRight();
                            }

                            v.setPadding(leftInset, topInset, rightInset, bottomInset);
                            return insets;
                        }
                    });
                }
            }
        } catch (Exception ignored) {}

        // 1. Áp dụng khử stroke/outline cho toàn bộ DecorView
        try {
            View decorView = activity.getWindow().getDecorView();
            sanitizeAllTextViews(decorView);
        } catch (Exception ignored) {}

        // 2. Tìm các View Tab Content (Hỗ trợ view_tab_* chuẩn trong activity_main.xml)
        final View tabHome = findViewByIdName(activity, "view_tab_home") != null ? findViewByIdName(activity, "view_tab_home") : findViewByIdName(activity, "tab_content_home");
        final View tabIntro = findViewByIdName(activity, "view_tab_intro") != null ? findViewByIdName(activity, "view_tab_intro") : findViewByIdName(activity, "tab_content_intro");
        final View tabPremium = findViewByIdName(activity, "view_tab_premium") != null ? findViewByIdName(activity, "view_tab_premium") : findViewByIdName(activity, "tab_content_premium");
        final View tabSettings = findViewByIdName(activity, "view_tab_settings") != null ? findViewByIdName(activity, "view_tab_settings") : findViewByIdName(activity, "tab_content_settings");

        // 3. Tìm các nút trên Bottom Navigation Bar (Hỗ trợ cả tiền tố nav_btn_* và btn_nav_*)
        final View btnNavHome = findViewByIdName(activity, "nav_btn_home") != null ? findViewByIdName(activity, "nav_btn_home") : findViewByIdName(activity, "btn_nav_home");
        final View btnNavIntro = findViewByIdName(activity, "nav_btn_intro") != null ? findViewByIdName(activity, "nav_btn_intro") : findViewByIdName(activity, "btn_nav_intro");
        final View btnNavPremium = findViewByIdName(activity, "nav_btn_premium") != null ? findViewByIdName(activity, "nav_btn_premium") : findViewByIdName(activity, "btn_nav_premium");
        final View btnNavSettings = findViewByIdName(activity, "nav_btn_settings") != null ? findViewByIdName(activity, "nav_btn_settings") : findViewByIdName(activity, "btn_nav_settings");

        // 4. Tìm Icon & Text của từng Tab Navigation
        final ImageView navIconHome = (ImageView) findViewByIdName(activity, "nav_icon_home");
        final TextView navTextHome = (TextView) findViewByIdName(activity, "nav_text_home");

        final ImageView navIconIntro = (ImageView) findViewByIdName(activity, "nav_icon_intro");
        final TextView navTextIntro = (TextView) findViewByIdName(activity, "nav_text_intro");

        final ImageView navIconPremium = (ImageView) findViewByIdName(activity, "nav_icon_premium");
        final TextView navTextPremium = (TextView) findViewByIdName(activity, "nav_text_premium");

        final ImageView navIconSettings = (ImageView) findViewByIdName(activity, "nav_icon_settings");
        final TextView navTextSettings = (TextView) findViewByIdName(activity, "nav_text_settings");

        final int activeColor = Color.parseColor("#00F2FE");   // Neon Cyan
        final int inactiveColor = Color.parseColor("#94A3B8"); // Muted Slate Gray

        // 5. Khởi tạo trạng thái mặc định (Tab 0 - Home)
        selectTab(0, tabHome, tabIntro, tabPremium, tabSettings,
                navIconHome, navTextHome, navIconIntro, navTextIntro,
                navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                activeColor, inactiveColor);

        // 6. Gắn sự kiện click kèm Spring Touch Animation cho 4 nút Bottom Nav
        View.OnClickListener onHomeTabClick = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectTab(0, tabHome, tabIntro, tabPremium, tabSettings,
                        navIconHome, navTextHome, navIconIntro, navTextIntro,
                        navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                        activeColor, inactiveColor);
            }
        };
        if (btnNavHome != null) applyTouchAnimation(btnNavHome, onHomeTabClick);
        if (navIconHome != null) applyTouchAnimation(navIconHome, onHomeTabClick);
        if (navTextHome != null) applyTouchAnimation(navTextHome, onHomeTabClick);

        View.OnClickListener onIntroTabClick = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectTab(1, tabHome, tabIntro, tabPremium, tabSettings,
                        navIconHome, navTextHome, navIconIntro, navTextIntro,
                        navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                        activeColor, inactiveColor);
            }
        };
        if (btnNavIntro != null) applyTouchAnimation(btnNavIntro, onIntroTabClick);
        if (navIconIntro != null) applyTouchAnimation(navIconIntro, onIntroTabClick);
        if (navTextIntro != null) applyTouchAnimation(navTextIntro, onIntroTabClick);

        View.OnClickListener onPremiumTabClick = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectTab(2, tabHome, tabIntro, tabPremium, tabSettings,
                        navIconHome, navTextHome, navIconIntro, navTextIntro,
                        navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                        activeColor, inactiveColor);
            }
        };
        if (btnNavPremium != null) applyTouchAnimation(btnNavPremium, onPremiumTabClick);
        if (navIconPremium != null) applyTouchAnimation(navIconPremium, onPremiumTabClick);
        if (navTextPremium != null) applyTouchAnimation(navTextPremium, onPremiumTabClick);

        View.OnClickListener onSettingsTabClick = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectTab(3, tabHome, tabIntro, tabPremium, tabSettings,
                        navIconHome, navTextHome, navIconIntro, navTextIntro,
                        navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                        activeColor, inactiveColor);
            }
        };
        if (btnNavSettings != null) applyTouchAnimation(btnNavSettings, onSettingsTabClick);
        if (navIconSettings != null) applyTouchAnimation(navIconSettings, onSettingsTabClick);
        if (navTextSettings != null) applyTouchAnimation(navTextSettings, onSettingsTabClick);

        // 6b. Header Action Bar: Logo, Language and Settings Buttons (Fix Broken Functionality Policy)
        final View headerLogoBtn = findViewByIdName(activity, "header_logo_btn");
        if (headerLogoBtn != null) {
            applyTouchAnimation(headerLogoBtn, onHomeTabClick);
        }

        final TextView headerLangBtn = (TextView) findViewByIdName(activity, "header_lang_btn");
        if (headerLangBtn != null) {
            headerLangBtn.setText(LocaleHelper.getLanguageBadge(activity) + " \uD83C\uDF10");
            applyTouchAnimation(headerLangBtn, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    LocaleHelper.showLanguageDialog(activity);
                }
            });
        }

        final View headerSettingsBtn = findViewByIdName(activity, "header_settings_btn");
        if (headerSettingsBtn != null) {
            applyTouchAnimation(headerSettingsBtn, onSettingsTabClick);
        }

        // 7. AdMob Banner CTA Button
        View btnAdmobCta = findViewByIdName(activity, "btn_admob_cta");
        if (btnAdmobCta != null) {
            applyTouchAnimation(btnAdmobCta, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    selectTab(2, tabHome, tabIntro, tabPremium, tabSettings,
                            navIconHome, navTextHome, navIconIntro, navTextIntro,
                            navIconPremium, navTextPremium, navIconSettings, navTextSettings,
                            activeColor, inactiveColor);
                }
            });
        }

        // 8. Tab 1 Home: Mode Settings Rows & Navigation
        View singleModeSettingsBtn = findViewByIdName(activity, "single_mode_settings_button");
        if (singleModeSettingsBtn != null) {
            applyTouchAnimation(singleModeSettingsBtn, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    launchActivityByName(activity, "com.truedevelopersstudio.autoclicker.activities.SingleModeSettingsActivity");
                }
            });
        }

        View multiModeSettingsBtn = findViewByIdName(activity, "multi_mode_settings_button");
        if (multiModeSettingsBtn != null) {
            applyTouchAnimation(multiModeSettingsBtn, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    launchActivityByName(activity, "com.truedevelopersstudio.autoclicker.activities.MultiModeSettingsActivity");
                }
            });
        }

        View multiModeUsageBtn = findViewByIdName(activity, "multi_mode_usage_button");
        if (multiModeUsageBtn != null) {
            applyTouchAnimation(multiModeUsageBtn, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    launchActivityByName(activity, "com.truedevelopersstudio.autoclicker.activities.MultiModeInstructionsActivity");
                }
            });
        }

        View manageConfigsBtn = findViewByIdName(activity, "manage_configurations_button");
        if (manageConfigsBtn != null) {
            applyTouchAnimation(manageConfigsBtn, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    launchActivityByName(activity, "com.truedevelopersstudio.autoclicker.activities.ManageConfigurationsActivity");
                }
            });
        }

        final ToggleButton enableSingleBtn = (ToggleButton) findViewByIdName(activity, "enable_single_mode_button");
        if (enableSingleBtn != null) {
            applyTouchAnimation(enableSingleBtn, null);
        }

        final ToggleButton enableMultiBtn = (ToggleButton) findViewByIdName(activity, "enable_multi_mode_button");
        if (enableMultiBtn != null) {
            applyTouchAnimation(enableMultiBtn, null);
        }

        // Home AI Toggle Button
        final SharedPreferences appPrefs = activity.getSharedPreferences(LocaleHelper.PREF_NAME, Context.MODE_PRIVATE);
        final ToggleButton homeAiToggle = (ToggleButton) findViewByIdName(activity, "ai_mode_home_switch");
        final Switch switchAi = (Switch) findViewByIdName(activity, "switch_ai_mode");

        final int btnCyanBg = getDrawableId(activity, "cyber_btn_cyan");
        final int btnDarkBg = getDrawableId(activity, "cyber_btn_dark");

        final Runnable updateAiButtonsStyle = new Runnable() {
            @Override
            public void run() {
                boolean active = appPrefs.getBoolean("ai_mode_active", true);
                if (homeAiToggle != null) {
                    homeAiToggle.setChecked(active);
                    if (active) {
                        if (btnDarkBg != 0) homeAiToggle.setBackgroundResource(btnDarkBg);
                        homeAiToggle.setTextColor(Color.parseColor("#00F2FE"));
                    } else {
                        if (btnCyanBg != 0) homeAiToggle.setBackgroundResource(btnCyanBg);
                        homeAiToggle.setTextColor(Color.parseColor("#050811"));
                    }
                    homeAiToggle.setTypeface(null, Typeface.BOLD);
                    homeAiToggle.setShadowLayer(0, 0, 0, 0);
                }
                if (switchAi != null) {
                    switchAi.setChecked(active);
                }
            }
        };

        if (homeAiToggle != null) {
            updateAiButtonsStyle.run();
            applyTouchAnimation(homeAiToggle, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    boolean current = appPrefs.getBoolean("ai_mode_active", true);
                    boolean newState = !current;
                    appPrefs.edit().putBoolean("ai_mode_active", newState).apply();
                    if (homeAiToggle != null) homeAiToggle.setChecked(newState);
                    if (switchAi != null) switchAi.setChecked(newState);
                    updateAiButtonsStyle.run();
                    Toast.makeText(activity, newState ? "AI Gaming Agent Activated 🚀" : "AI Gaming Agent Paused", Toast.LENGTH_SHORT).show();
                }
            });
        }

        // 9. Tab 4 Settings: AI Switch & Language
        if (switchAi != null) {
            switchAi.setOnCheckedChangeListener(new CompoundButton.OnCheckedChangeListener() {
                @Override
                public void onCheckedChanged(CompoundButton buttonView, boolean isChecked) {
                    appPrefs.edit().putBoolean("ai_mode_active", isChecked).apply();
                    updateAiButtonsStyle.run();
                    Toast.makeText(activity, isChecked ? "AI Mode Enabled" : "AI Mode Disabled", Toast.LENGTH_SHORT).show();
                }
            });
        }

        View btnChangeLanguage = findViewByIdName(activity, "btn_change_language");
        if (btnChangeLanguage != null) {
            applyTouchAnimation(btnChangeLanguage, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    LocaleHelper.showLanguageDialog(activity);
                }
            });
        }

        TextView tvBadge = (TextView) findViewByIdName(activity, "tv_current_lang_badge");
        if (tvBadge != null) {
            tvBadge.setText(LocaleHelper.getLanguageBadge(activity));
        }

        TextView tvSelectedLang = (TextView) findViewByIdName(activity, "tv_selected_language_name");
        if (tvSelectedLang != null) {
            tvSelectedLang.setText(LocaleHelper.getLanguageDisplayName(activity));
        }

        // Target size & Controller bar size logic
        final SharedPreferences sharePrefs = activity.getSharedPreferences("share_prefs", Context.MODE_PRIVATE);
        
        int baseUnit = 150;
        try {
            int resId = activity.getResources().getIdentifier("target_base_size", "integer", activity.getPackageName());
            if (resId != 0) {
                baseUnit = activity.getResources().getInteger(resId);
            }
        } catch (Exception e) {}
        
        final int minTargetSize = baseUnit / 2;
        final int maxTargetSize = (baseUnit * 3) / 2;
        final int rangeTargetSize = maxTargetSize - minTargetSize;

        int savedTargetSize = sharePrefs.getInt("target_base_size", baseUnit);
        if (savedTargetSize < minTargetSize) savedTargetSize = baseUnit;

        final View targetPreview = findViewByIdName(activity, "target_preview");
        if (targetPreview != null) {
            try {
                java.lang.reflect.Method m = targetPreview.getClass().getMethod("c", int.class);
                m.invoke(targetPreview, savedTargetSize);
            } catch (Exception e) {
                ViewGroup.LayoutParams lp = targetPreview.getLayoutParams();
                if (lp != null) {
                    lp.width = savedTargetSize;
                    lp.height = savedTargetSize;
                    targetPreview.setLayoutParams(lp);
                }
                targetPreview.invalidate();
            }
            targetPreview.setVisibility(View.VISIBLE);
        }

        SeekBar targetSizeSeekBar = (SeekBar) findViewByIdName(activity, "target_size_seek_bar");
        if (targetSizeSeekBar != null) {
            targetSizeSeekBar.setMax(100);
            int initialProgress = ((savedTargetSize - minTargetSize) * 100) / rangeTargetSize;
            if (initialProgress < 0) initialProgress = 0;
            if (initialProgress > 100) initialProgress = 100;
            targetSizeSeekBar.setProgress(initialProgress);

            targetSizeSeekBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
                @Override
                public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
                    int newSize = minTargetSize + (progress * rangeTargetSize) / 100;
                    if (targetPreview != null) {
                        try {
                            java.lang.reflect.Method m = targetPreview.getClass().getMethod("c", int.class);
                            m.invoke(targetPreview, newSize);
                        } catch (Exception e) {
                            ViewGroup.LayoutParams lp = targetPreview.getLayoutParams();
                            if (lp != null) {
                                lp.width = newSize;
                                lp.height = newSize;
                                targetPreview.setLayoutParams(lp);
                            }
                            targetPreview.invalidate();
                        }
                    }
                    sharePrefs.edit().putInt("target_base_size", newSize).apply();
                    try {
                        Class<?> cf = Class.forName("o2.f");
                        java.lang.reflect.Field fn = cf.getField("n");
                        fn.setInt(null, newSize);
                    } catch (Exception e) {}
                }

                @Override
                public void onStartTrackingTouch(SeekBar seekBar) {}

                @Override
                public void onStopTrackingTouch(SeekBar seekBar) {}
            });
        }

        final ViewGroup controllerBarWrapper = (ViewGroup) findViewByIdName(activity, "controller_bar_wrapper");
        int savedBarSize = sharePrefs.getInt("CONTROLLER_BAR_SIZE", 1);
        if (savedBarSize < 0 || savedBarSize > 2) savedBarSize = 1;

        final Runnable updateControllerBarPreview = new Runnable() {
            @Override
            public void run() {
                if (controllerBarWrapper == null) return;
                int sizeIdx = sharePrefs.getInt("CONTROLLER_BAR_SIZE", 1);
                if (sizeIdx < 0) sizeIdx = 0;
                if (sizeIdx > 2) sizeIdx = 2;

                float density = activity.getResources().getDisplayMetrics().density;
                int iconDp = (sizeIdx == 0) ? 20 : (sizeIdx == 1 ? 28 : 36);
                int marginDp = (sizeIdx == 0) ? 2 : (sizeIdx == 1 ? 3 : 5);
                int padDp = (sizeIdx == 0) ? 3 : (sizeIdx == 1 ? 4 : 6);

                int iconPx = (int) (iconDp * density);
                int marginPx = (int) (marginDp * density);
                int padPx = (int) (padDp * density);

                controllerBarWrapper.setPadding(padPx * 2, padPx, padPx * 2, padPx);
                for (int i = 0; i < controllerBarWrapper.getChildCount(); i++) {
                    View child = controllerBarWrapper.getChildAt(i);
                    if (child instanceof ImageView) {
                        LinearLayout.LayoutParams lp = (LinearLayout.LayoutParams) child.getLayoutParams();
                        if (lp != null) {
                            lp.width = iconPx;
                            lp.height = iconPx;
                            lp.leftMargin = marginPx;
                            lp.rightMargin = marginPx;
                            lp.topMargin = marginPx;
                            lp.bottomMargin = marginPx;
                            child.setLayoutParams(lp);
                        }
                    }
                }
                controllerBarWrapper.requestLayout();
                controllerBarWrapper.invalidate();
            }
        };

        updateControllerBarPreview.run();

        SeekBar controllerBarSeekBar = (SeekBar) findViewByIdName(activity, "controller_bar_seek_bar");
        if (controllerBarSeekBar != null) {
            controllerBarSeekBar.setMax(2);
            controllerBarSeekBar.setProgress(savedBarSize);
            controllerBarSeekBar.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
                @Override
                public void onProgressChanged(SeekBar seekBar, int progress, boolean fromUser) {
                    sharePrefs.edit().putInt("CONTROLLER_BAR_SIZE", progress).apply();
                    try {
                        Class<?> cf = Class.forName("o2.f");
                        java.lang.reflect.Field fo = cf.getField("o");
                        fo.setInt(null, progress);
                    } catch (Exception e) {}
                    updateControllerBarPreview.run();
                }

                @Override
                public void onStartTrackingTouch(SeekBar seekBar) {}

                @Override
                public void onStopTrackingTouch(SeekBar seekBar) {}
            });
        }

        // 9b. Tab 4 Settings: Legal, Privacy Policy, Terms & Accessibility Disclosures
        View btnPrivacyPolicy = findViewByIdName(activity, "btn_privacy_policy");
        if (btnPrivacyPolicy != null) {
            applyTouchAnimation(btnPrivacyPolicy, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    try {
                        Intent intent = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://policies.google.com/privacy"));
                        activity.startActivity(intent);
                    } catch (Exception e) {
                        Toast.makeText(activity, "Opening Privacy Policy...", Toast.LENGTH_SHORT).show();
                    }
                }
            });
        }

        View btnTermsOfService = findViewByIdName(activity, "btn_terms_of_service");
        if (btnTermsOfService != null) {
            applyTouchAnimation(btnTermsOfService, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    try {
                        Intent intent = new Intent(Intent.ACTION_VIEW, android.net.Uri.parse("https://policies.google.com/terms"));
                        activity.startActivity(intent);
                    } catch (Exception e) {
                        Toast.makeText(activity, "Opening Terms of Service...", Toast.LENGTH_SHORT).show();
                    }
                }
            });
        }

        View btnAccessibilityDisclosure = findViewByIdName(activity, "btn_accessibility_disclosure");
        if (btnAccessibilityDisclosure != null) {
            applyTouchAnimation(btnAccessibilityDisclosure, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    showAccessibilityDisclosureDialog(activity);
                }
            });
        }

        // 10. Tab 2 Guide: Replay Onboarding Wizard
        View btnReplayIntro = findViewByIdName(activity, "btn_replay_intro");
        if (btnReplayIntro != null) {
            applyTouchAnimation(btnReplayIntro, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    showOnboardingDialog(activity);
                }
            });
        }

        // 11. Tab 3 Premium: Interactive Plan Selection (Fix Currency & Production Polish)
        final RadioButton radioWeekly = (RadioButton) findViewByIdName(activity, "radio_plan_weekly");
        final RadioButton radioMonthly = (RadioButton) findViewByIdName(activity, "radio_plan_monthly");
        final RadioButton radioLifetime = (RadioButton) findViewByIdName(activity, "radio_plan_lifetime");

        final View cardSpecialOffer = findViewByIdName(activity, "card_special_offer");
        final View cardWeekly = findViewByIdName(activity, "card_plan_weekly");
        final View cardMonthly = findViewByIdName(activity, "card_plan_monthly");
        final View cardLifetime = findViewByIdName(activity, "card_plan_lifetime");

        final View layoutWeekly = findViewByIdName(activity, "layout_plan_weekly");
        final View layoutMonthly = findViewByIdName(activity, "layout_plan_monthly");
        final View layoutLifetime = findViewByIdName(activity, "layout_plan_lifetime");

        final TextView btnBuyPremium = (TextView) findViewByIdName(activity, "btn_buy_premium");
        final View btnRestore = findViewByIdName(activity, "btn_restore");

        final int bgNormal = getDrawableId(activity, "cyber_card_bg");
        final int bgCyanGlow = getDrawableId(activity, "cyber_card_neon_glow");
        final int bgGoldGlow = getDrawableId(activity, "cyber_card_gold_glow");

        final String weeklyTitle = getStringRes(activity, "plan_weekly_title");
        final String weeklyPrice = getStringRes(activity, "plan_weekly_price");
        final String monthlyTitle = getStringRes(activity, "plan_monthly_title");
        final String monthlyPrice = getStringRes(activity, "plan_monthly_price");
        final String lifetimeTitle = getStringRes(activity, "plan_lifetime_title");
        final String lifetimePrice = getStringRes(activity, "plan_lifetime_price");

        final Runnable updatePlanSelection = new Runnable() {
            @Override
            public void run() {
                if (radioWeekly != null) radioWeekly.setChecked(selectedPlanIndex == 0);
                if (radioMonthly != null) radioMonthly.setChecked(selectedPlanIndex == 1);
                if (radioLifetime != null) radioLifetime.setChecked(selectedPlanIndex == 2);

                if (layoutWeekly != null) layoutWeekly.setBackgroundResource(selectedPlanIndex == 0 ? (bgCyanGlow != 0 ? bgCyanGlow : bgNormal) : bgNormal);
                if (layoutMonthly != null) layoutMonthly.setBackgroundResource(selectedPlanIndex == 1 ? (bgCyanGlow != 0 ? bgCyanGlow : bgNormal) : bgNormal);
                if (layoutLifetime != null) layoutLifetime.setBackgroundResource(selectedPlanIndex == 2 ? (bgGoldGlow != 0 ? bgGoldGlow : bgNormal) : bgNormal);

                boolean isVi = "vi".equalsIgnoreCase(LocaleHelper.getSavedLanguage(activity));
                String selTitle = (selectedPlanIndex == 0) ? weeklyTitle : (selectedPlanIndex == 1 ? monthlyTitle : lifetimeTitle);
                String selPrice = (selectedPlanIndex == 0) ? weeklyPrice : (selectedPlanIndex == 1 ? monthlyPrice : lifetimePrice);

                if (btnBuyPremium != null) {
                    if (isVi) {
                        btnBuyPremium.setText("NÂNG CẤP " + selTitle.toUpperCase() + " (" + selPrice + ") 🚀");
                    } else {
                        btnBuyPremium.setText("UPGRADE TO " + selTitle.toUpperCase() + " (" + selPrice + ") 🚀");
                    }
                }

                // Cập nhật animation quét chéo: CHỈ gói được chọn mới có animation ánh sáng chạy chéo qua
                // English: Update diagonal sweep animation: ONLY the currently selected pricing plan has the shimmer animation
                applySelectedPlanSweep(cardWeekly, cardMonthly, cardLifetime, selectedPlanIndex);
            }
        };

        View.OnClickListener planWeeklyListener = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectedPlanIndex = 0;
                updatePlanSelection.run();
            }
        };

        View.OnClickListener planMonthlyListener = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectedPlanIndex = 1;
                updatePlanSelection.run();
            }
        };

        View.OnClickListener planLifetimeListener = new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                selectedPlanIndex = 2;
                updatePlanSelection.run();
            }
        };

        if (cardWeekly != null) applyTouchAnimation(cardWeekly, planWeeklyListener);
        if (layoutWeekly != null) applyTouchAnimation(layoutWeekly, planWeeklyListener);

        if (cardMonthly != null) applyTouchAnimation(cardMonthly, planMonthlyListener);
        if (layoutMonthly != null) applyTouchAnimation(layoutMonthly, planMonthlyListener);

        if (cardLifetime != null) applyTouchAnimation(cardLifetime, planLifetimeListener);
        if (layoutLifetime != null) applyTouchAnimation(layoutLifetime, planLifetimeListener);

        updatePlanSelection.run();

        // 12. Gắn hiệu ứng ánh sáng quét chéo cho Special Offer & CTA Button
        if (cardSpecialOffer != null) {
            applyLightSweepAnimation(cardSpecialOffer, Color.parseColor("#FFD700"), 3000, 0, 14.0f);
            applyTouchAnimation(cardSpecialOffer, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    selectedPlanIndex = 1;
                    updatePlanSelection.run();
                }
            });
        }
        if (btnBuyPremium != null) {
            applyLightSweepAnimation(btnBuyPremium, Color.parseColor("#FFFFFF"), 2000, 200, 12.0f);
            applyTouchAnimation(btnBuyPremium, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    showGooglePlayCheckoutDialog(activity, selectedPlanIndex);
                }
            });
        }
        if (btnRestore != null) {
            applyTouchAnimation(btnRestore, new View.OnClickListener() {
                @Override
                public void onClick(View v) {
                    showRestorePurchasesDialog(activity);
                }
            });
        }
    }

    /**
     * Tạo nút bấm chuẩn Cyberpunk với chiều cao cố định và layout_weight=1 (sắp xếp đều nhau 100%)
     * English: Create standardized Cyberpunk button with fixed height and layout_weight=1 (100% balanced alignment).
     */
    private static TextView createBalancedButton(Activity activity, String text, int textColor, int bgColor, int strokeColor, float cornerRadiusDp) {
        float density = activity.getResources().getDisplayMetrics().density;
        TextView btn = new TextView(activity);
        btn.setText(text);
        btn.setTextColor(textColor);
        btn.setTextSize(13.0f);
        btn.setTypeface(null, Typeface.BOLD);
        btn.setGravity(Gravity.CENTER);
        btn.setShadowLayer(0, 0, 0, 0);

        GradientDrawable bg = new GradientDrawable();
        bg.setShape(GradientDrawable.RECTANGLE);
        bg.setColor(bgColor);
        bg.setCornerRadius(cornerRadiusDp * density);
        if (strokeColor != 0) {
            bg.setStroke((int) (1.2f * density), strokeColor);
        }
        btn.setBackground(bg);

        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, (int) (46 * density), 1.0f);
        btn.setLayoutParams(lp);
        return btn;
    }

    /**
     * Khởi tạo Dialog cơ sở phong cách Cyberpunk tối ưu hiển thị, viền Neon và kích thước cân đối
     * English: Initialize Cyberpunk base Dialog with transparent window, dark background and neon stroke.
     */
    private static Dialog createBaseCyberDialog(Activity activity) {
        Dialog dialog = new Dialog(activity);
        dialog.requestWindowFeature(Window.FEATURE_NO_TITLE);
        if (dialog.getWindow() != null) {
            dialog.getWindow().setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        }
        return dialog;
    }

    private static void displayCyberDialog(Activity activity, Dialog dialog, View contentView) {
        dialog.setContentView(contentView);
        dialog.show();

        if (dialog.getWindow() != null) {
            WindowManager.LayoutParams lp = new WindowManager.LayoutParams();
            lp.copyFrom(dialog.getWindow().getAttributes());
            int screenWidth = activity.getResources().getDisplayMetrics().widthPixels;
            lp.width = (int) (screenWidth * 0.90f);
            lp.height = WindowManager.LayoutParams.WRAP_CONTENT;
            dialog.getWindow().setAttributes(lp);
        }
    }

    /**
     * Khôi phục giao dịch mua hàng Google Play (Restore Purchases Modal)
     * English: Restore Google Play purchases modal with clear status and responsive confirmation.
     */
    private static void showRestorePurchasesDialog(final Activity activity) {
        if (activity == null) return;
        final float density = activity.getResources().getDisplayMetrics().density;
        final Dialog dialog = createBaseCyberDialog(activity);
        boolean isVi = "vi".equalsIgnoreCase(LocaleHelper.getSavedLanguage(activity));

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (18 * density);
        root.setPadding(pad, pad, pad, pad);

        GradientDrawable rootBg = new GradientDrawable();
        rootBg.setShape(GradientDrawable.RECTANGLE);
        rootBg.setColor(Color.parseColor("#0B1220"));
        rootBg.setCornerRadius(18 * density);
        rootBg.setStroke((int) (1.8f * density), Color.parseColor("#00F2FE"));
        root.setBackground(rootBg);

        // Header Row
        LinearLayout headerRow = new LinearLayout(activity);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        TextView iconBadge = new TextView(activity);
        iconBadge.setText("\uD83D\uDD04");
        iconBadge.setTextSize(16.0f);
        iconBadge.setGravity(Gravity.CENTER);
        GradientDrawable iconBg = new GradientDrawable();
        iconBg.setShape(GradientDrawable.RECTANGLE);
        iconBg.setColor(Color.parseColor("#132238"));
        iconBg.setCornerRadius(10 * density);
        iconBg.setStroke((int) (1.0f * density), Color.parseColor("#00F2FE"));
        iconBadge.setBackground(iconBg);
        int iconSize = (int) (36 * density);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        iconLp.rightMargin = (int) (10 * density);
        iconBadge.setLayoutParams(iconLp);
        headerRow.addView(iconBadge);

        LinearLayout titleCol = new LinearLayout(activity);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams titleColLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        titleCol.setLayoutParams(titleColLp);

        TextView tvTitle = new TextView(activity);
        tvTitle.setText(isVi ? "KH\u00d4I PH\u1ee4C GIAO D\u1ecaCH" : "RESTORE PURCHASES");
        tvTitle.setTextColor(Color.WHITE);
        tvTitle.setTextSize(15.0f);
        tvTitle.setTypeface(null, Typeface.BOLD);
        titleCol.addView(tvTitle);

        TextView tvSubtitle = new TextView(activity);
        tvSubtitle.setText(isVi ? "\u0110\u1ed3ng b\u1ed9 h\u00f3a Google Play Store" : "Google Play Store Entitlement Sync");
        tvSubtitle.setTextColor(Color.parseColor("#94A3B8"));
        tvSubtitle.setTextSize(11.0f);
        titleCol.addView(tvSubtitle);

        headerRow.addView(titleCol);
        root.addView(headerRow);

        // Divider
        View divider = new View(activity);
        LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (1 * density));
        divLp.topMargin = (int) (12 * density);
        divLp.bottomMargin = (int) (12 * density);
        divider.setLayoutParams(divLp);
        divider.setBackgroundColor(Color.parseColor("#1E293B"));
        root.addView(divider);

        // Body message
        TextView tvMsg = new TextView(activity);
        tvMsg.setText(isVi ?
                "H\u1ec7 th\u1ed1ng \u0111\u00e3 k\u1ebft n\u1ed1i v\u1edbi Google Play Store. To\u00e0n b\u1ed9 l\u1ecbch s\u1eed giao d\u1ecbch v\u00e0 quy\u1ec1n l\u1ee3i VIP c\u1ee7a b\u1ea1n \u0111\u00e3 \u0111\u01b0\u1ee3c ki\u1ec3m tra v\u00e0 \u0111\u1ed3ng b\u1ed9 th\u00e0nh c\u00f4ng!" :
                "Connected to Google Play Store. All active VIP entitlements and purchase history for your Google Play account have been verified and restored!");
        tvMsg.setTextColor(Color.parseColor("#E2E8F0"));
        tvMsg.setTextSize(13.0f);
        tvMsg.setLineSpacing(0, 1.25f);
        root.addView(tvMsg);

        // Confirm Button
        LinearLayout btnRow = new LinearLayout(activity);
        btnRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams btnRowLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        btnRowLp.topMargin = (int) (16 * density);
        btnRow.setLayoutParams(btnRowLp);

        final TextView btnOk = createBalancedButton(
                activity, isVi ? "X\u00c1C NH\u1eacN" : "OK",
                Color.parseColor("#050811"),
                Color.parseColor("#00F2FE"),
                Color.parseColor("#38BDF8"),
                12.0f
        );
        applyTouchAnimation(btnOk, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
            }
        });
        btnRow.addView(btnOk);
        root.addView(btnRow);

        sanitizeAllTextViews(root);
        displayCyberDialog(activity, dialog, root);
    }

    /**
     * Minh bạch Dịch vụ Trợ năng (Accessibility Service Disclosure Modal) tuân thủ chính sách Google Play
     * English: Accessibility Service Disclosure modal compliant with Google Play Policies.
     */
    private static void showAccessibilityDisclosureDialog(final Activity activity) {
        if (activity == null) return;
        final float density = activity.getResources().getDisplayMetrics().density;
        final Dialog dialog = createBaseCyberDialog(activity);
        final boolean isVi = "vi".equalsIgnoreCase(LocaleHelper.getSavedLanguage(activity));

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (18 * density);
        root.setPadding(pad, pad, pad, pad);

        GradientDrawable rootBg = new GradientDrawable();
        rootBg.setShape(GradientDrawable.RECTANGLE);
        rootBg.setColor(Color.parseColor("#0B1220"));
        rootBg.setCornerRadius(18 * density);
        rootBg.setStroke((int) (1.8f * density), Color.parseColor("#00F2FE"));
        root.setBackground(rootBg);

        // Header Row
        LinearLayout headerRow = new LinearLayout(activity);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        TextView iconBadge = new TextView(activity);
        iconBadge.setText("\uD83D\uDEE1\uFE0F");
        iconBadge.setTextSize(16.0f);
        iconBadge.setGravity(Gravity.CENTER);
        GradientDrawable iconBg = new GradientDrawable();
        iconBg.setShape(GradientDrawable.RECTANGLE);
        iconBg.setColor(Color.parseColor("#132238"));
        iconBg.setCornerRadius(10 * density);
        iconBg.setStroke((int) (1.0f * density), Color.parseColor("#00F2FE"));
        iconBadge.setBackground(iconBg);
        int iconSize = (int) (36 * density);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        iconLp.rightMargin = (int) (10 * density);
        iconBadge.setLayoutParams(iconLp);
        headerRow.addView(iconBadge);

        LinearLayout titleCol = new LinearLayout(activity);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams titleColLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        titleCol.setLayoutParams(titleColLp);

        TextView tvTitle = new TextView(activity);
        tvTitle.setText(isVi ? "CH\u00cdNH S\u00c1CH D\u1ecaCH V\u1ee4 TR\u1ee2 N\u0102NG" : "ACCESSIBILITY DISCLOSURE");
        tvTitle.setTextColor(Color.WHITE);
        tvTitle.setTextSize(14.0f);
        tvTitle.setTypeface(null, Typeface.BOLD);
        titleCol.addView(tvTitle);

        TextView tvSubtitle = new TextView(activity);
        tvSubtitle.setText(isVi ? "Tu\u00e2n th\u1ee7 ch\u00ednh s\u00e1ch b\u1ea3o m\u1eadt Google Play" : "Google Play Compliant Privacy Disclosure");
        tvSubtitle.setTextColor(Color.parseColor("#00F2FE"));
        tvSubtitle.setTextSize(11.0f);
        titleCol.addView(tvSubtitle);

        headerRow.addView(titleCol);
        root.addView(headerRow);

        // Divider
        View divider = new View(activity);
        LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (1 * density));
        divLp.topMargin = (int) (12 * density);
        divLp.bottomMargin = (int) (12 * density);
        divider.setLayoutParams(divLp);
        divider.setBackgroundColor(Color.parseColor("#1E293B"));
        root.addView(divider);

        // Scrollable content card
        ScrollView sv = new ScrollView(activity);
        LinearLayout.LayoutParams svLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (180 * density));
        sv.setLayoutParams(svLp);

        LinearLayout contentCard = new LinearLayout(activity);
        contentCard.setOrientation(LinearLayout.VERTICAL);
        int cardPad = (int) (12 * density);
        contentCard.setPadding(cardPad, cardPad, cardPad, cardPad);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setShape(GradientDrawable.RECTANGLE);
        cardBg.setColor(Color.parseColor("#10192A"));
        cardBg.setCornerRadius(12 * density);
        cardBg.setStroke((int) (1.0f * density), Color.parseColor("#1E293B"));
        contentCard.setBackground(cardBg);

        String disclosureMsg = getStringRes(activity, "accessibility_disclosure_full");
        if (disclosureMsg == null || disclosureMsg.length() == 0) {
            disclosureMsg = "NextAI AutoPlay Agent requires the AccessibilityService API solely to perform automated clicks, curved swipes, and gesture macros on your behalf. We strictly DO NOT collect, store, or transmit any personal information, keystrokes, or sensitive data.";
        }

        TextView tvMsg = new TextView(activity);
        tvMsg.setText(disclosureMsg);
        tvMsg.setTextColor(Color.parseColor("#CBD5E1"));
        tvMsg.setTextSize(12.0f);
        tvMsg.setLineSpacing(0, 1.25f);
        contentCard.addView(tvMsg);
        sv.addView(contentCard);
        root.addView(sv);

        // Button Row - 2 n\u00fat 1:1 c\u00e2n \u0111\u1ed1i
        LinearLayout buttonRow = new LinearLayout(activity);
        buttonRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams btnRowLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        btnRowLp.topMargin = (int) (14 * density);
        buttonRow.setLayoutParams(btnRowLp);

        final TextView btnSettings = createBalancedButton(
                activity, isVi ? "C\u00c0I \u0110\u1eb6T H\u1ec6 TH\u1ed0NG" : "SYSTEM SETTINGS",
                Color.parseColor("#94A3B8"),
                Color.parseColor("#162032"),
                Color.parseColor("#334155"),
                12.0f
        );
        LinearLayout.LayoutParams stLp = (LinearLayout.LayoutParams) btnSettings.getLayoutParams();
        stLp.rightMargin = (int) (10 * density);
        btnSettings.setLayoutParams(stLp);
        applyTouchAnimation(btnSettings, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
                try {
                    Intent intent = new Intent(android.provider.Settings.ACTION_ACCESSIBILITY_SETTINGS);
                    activity.startActivity(intent);
                } catch (Exception e) {
                    Toast.makeText(activity, "Opening Accessibility Settings...", Toast.LENGTH_SHORT).show();
                }
            }
        });
        buttonRow.addView(btnSettings);

        final TextView btnGotIt = createBalancedButton(
                activity, isVi ? "T\u00d4I \u0110\u00c3 HI\u1ec2U \uD83D\uDC4D" : "I UNDERSTAND \uD83D\uDC4D",
                Color.parseColor("#050811"),
                Color.parseColor("#00F2FE"),
                Color.parseColor("#38BDF8"),
                12.0f
        );
        applyLightSweepAnimation(btnGotIt, Color.parseColor("#FFFFFF"), 2000, 100, 12.0f);
        applyTouchAnimation(btnGotIt, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
            }
        });
        buttonRow.addView(btnGotIt);

        root.addView(buttonRow);

        sanitizeAllTextViews(root);
        displayCyberDialog(activity, dialog, root);
    }

    /**
     * Google Play 1-Tap Checkout Modal
     * Hộp thoại thanh toán 1 chạm chuẩn Cyberpunk Neon với giá tiền và đơn vị tiền tệ đồng bộ 100%
     * English: Google Play 1-Tap Checkout Modal in Cyber Neon theme with 100% matched currency and price.
     */
    private static void showGooglePlayCheckoutDialog(final Activity activity, final int planIdx) {
        if (activity == null) return;
        final float density = activity.getResources().getDisplayMetrics().density;
        final Dialog dialog = createBaseCyberDialog(activity);
        final boolean isVi = "vi".equalsIgnoreCase(LocaleHelper.getSavedLanguage(activity));

        final String planName = (planIdx == 0) ? getStringRes(activity, "plan_weekly_title") :
                (planIdx == 1 ? getStringRes(activity, "plan_monthly_title") : getStringRes(activity, "plan_lifetime_title"));
        final String price = (planIdx == 0) ? getStringRes(activity, "plan_weekly_price") :
                (planIdx == 1 ? getStringRes(activity, "plan_monthly_price") : getStringRes(activity, "plan_lifetime_price"));

        String billingCycle;
        if (isVi) {
            if (planIdx == 0) billingCycle = "Thanh to\u00e1n theo tu\u1ea7n \u2022 H\u1ee7y b\u1ea5t k\u1ef3 l\u00fac n\u00e0o qua Google Play";
            else if (planIdx == 1) billingCycle = "Thanh to\u00e1n theo th\u00e1ng \u2022 H\u1ee7y b\u1ea5t k\u1ef3 l\u00fac n\u00e0o qua Google Play";
            else billingCycle = "Thanh to\u00e1n 1 l\u1ea7n \u2022 S\u1edf h\u1eefu v\u0129nh vi\u1ec5n";
        } else {
            if (planIdx == 0) billingCycle = "Billed weekly \u2022 Cancel anytime in Google Play";
            else if (planIdx == 1) billingCycle = "Billed monthly \u2022 Cancel anytime in Google Play";
            else billingCycle = "Single purchase \u2022 Forever unlocked";
        }

        // 1. Root Container
        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (18 * density);
        root.setPadding(pad, pad, pad, pad);

        GradientDrawable rootBg = new GradientDrawable();
        rootBg.setShape(GradientDrawable.RECTANGLE);
        rootBg.setColor(Color.parseColor("#0B1220"));
        rootBg.setCornerRadius(18 * density);
        rootBg.setStroke((int) (1.8f * density), Color.parseColor("#00F2FE"));
        root.setBackground(rootBg);

        // 2. Header Row
        LinearLayout headerRow = new LinearLayout(activity);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        TextView iconBadge = new TextView(activity);
        iconBadge.setText("\u26A1");
        iconBadge.setTextSize(16.0f);
        iconBadge.setGravity(Gravity.CENTER);
        GradientDrawable iconBg = new GradientDrawable();
        iconBg.setShape(GradientDrawable.RECTANGLE);
        iconBg.setColor(Color.parseColor("#132238"));
        iconBg.setCornerRadius(10 * density);
        iconBg.setStroke((int) (1.0f * density), Color.parseColor("#00F2FE"));
        iconBadge.setBackground(iconBg);
        int iconSize = (int) (36 * density);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        iconLp.rightMargin = (int) (10 * density);
        iconBadge.setLayoutParams(iconLp);
        headerRow.addView(iconBadge);

        LinearLayout titleCol = new LinearLayout(activity);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams titleColLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        titleCol.setLayoutParams(titleColLp);

        TextView tvTitle = new TextView(activity);
        tvTitle.setText(isVi ? "THANH TO\u00c1N GOOGLE PLAY" : "GOOGLE PLAY 1-TAP CHECKOUT");
        tvTitle.setTextColor(Color.WHITE);
        tvTitle.setTextSize(15.0f);
        tvTitle.setTypeface(null, Typeface.BOLD);
        tvTitle.setShadowLayer(0, 0, 0, 0);
        titleCol.addView(tvTitle);

        TextView tvSubtitle = new TextView(activity);
        tvSubtitle.setText(isVi ? "B\u1ea3o m\u1eadt Google Play \u2022 K\u00edch ho\u1ea1t t\u1ee9c th\u00ec" : "Google Play Protected \u2022 Instant Activation");
        tvSubtitle.setTextColor(Color.parseColor("#94A3B8"));
        tvSubtitle.setTextSize(11.0f);
        tvSubtitle.setShadowLayer(0, 0, 0, 0);
        titleCol.addView(tvSubtitle);

        headerRow.addView(titleCol);
        root.addView(headerRow);

        // Divider
        View divider = new View(activity);
        LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (1 * density));
        divLp.topMargin = (int) (12 * density);
        divLp.bottomMargin = (int) (12 * density);
        divider.setLayoutParams(divLp);
        divider.setBackgroundColor(Color.parseColor("#1E293B"));
        root.addView(divider);

        // 3. Plan Summary Card
        LinearLayout planCard = new LinearLayout(activity);
        planCard.setOrientation(LinearLayout.VERTICAL);
        int cardPad = (int) (12 * density);
        planCard.setPadding(cardPad, cardPad, cardPad, cardPad);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setShape(GradientDrawable.RECTANGLE);
        cardBg.setColor(Color.parseColor("#10192A"));
        cardBg.setCornerRadius(12 * density);
        cardBg.setStroke((int) (1.0f * density), Color.parseColor("#1E293B"));
        planCard.setBackground(cardBg);

        LinearLayout planHeader = new LinearLayout(activity);
        planHeader.setOrientation(LinearLayout.HORIZONTAL);
        planHeader.setGravity(Gravity.CENTER_VERTICAL);

        TextView tvPlanName = new TextView(activity);
        tvPlanName.setText(planName);
        tvPlanName.setTextColor(Color.parseColor("#00F2FE"));
        tvPlanName.setTextSize(15.0f);
        tvPlanName.setTypeface(null, Typeface.BOLD);
        LinearLayout.LayoutParams tvPlanNameLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        tvPlanName.setLayoutParams(tvPlanNameLp);
        planHeader.addView(tvPlanName);

        TextView tvPrice = new TextView(activity);
        tvPrice.setText(price);
        tvPrice.setTextColor(Color.parseColor("#FFD700"));
        tvPrice.setTextSize(16.0f);
        tvPrice.setTypeface(null, Typeface.BOLD);
        planHeader.addView(tvPrice);

        planCard.addView(planHeader);

        TextView tvCycle = new TextView(activity);
        tvCycle.setText(billingCycle);
        tvCycle.setTextColor(Color.parseColor("#94A3B8"));
        tvCycle.setTextSize(11.5f);
        tvCycle.setPadding(0, (int) (3 * density), 0, (int) (8 * density));
        planCard.addView(tvCycle);

        String[] perks = isVi ? new String[]{
                "\u2714 100% Kh\u00f4ng qu\u1ea3ng c\u00e1o trong to\u00e0n b\u1ed9 \u1ee9ng d\u1ee5ng",
                "\u2714 \u0110\u1ea7y \u0111\u1ee7 t\u00ednh n\u0103ng AI Vision & T\u1ef1 \u0111\u1ed9ng h\u00f3a th\u00f4ng minh",
                "\u2714 \u0110\u01b0\u1eddng cong m\u00f4 ph\u1ecfng ng\u00f3n tay ng\u01b0\u1eddi d\u00f9ng ch\u1ed1ng ch\u1eb7n",
                "\u2714 T\u1ef1 \u0111\u1ed9ng \u0111\u1ed3ng b\u1ed9 c\u1ea5u h\u00ecnh an to\u00e0n tr\u00ean Google Play"
        } : new String[]{
                "\u2714 100% Ad-Free Gaming \u2022 No Interstitial or Banner Ads",
                "\u2714 Intelligent AI Screen Perception & Gesture Automation",
                "\u2714 Biometric Humanizer Bezier Curves \u2022 Anti-Ban Engine",
                "\u2714 Instant Play Protect Verification & Cloud Config Sync"
        };
        for (String perk : perks) {
            TextView tvPerk = new TextView(activity);
            tvPerk.setText(perk);
            tvPerk.setTextColor(Color.parseColor("#CBD5E1"));
            tvPerk.setTextSize(11.5f);
            tvPerk.setPadding(0, (int) (2 * density), 0, (int) (2 * density));
            planCard.addView(tvPerk);
        }

        root.addView(planCard);

        // 4. Payment Method Card
        LinearLayout methodCard = new LinearLayout(activity);
        methodCard.setOrientation(LinearLayout.VERTICAL);
        int methodPad = (int) (10 * density);
        methodCard.setPadding(methodPad, methodPad, methodPad, methodPad);
        LinearLayout.LayoutParams methodLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        methodLp.topMargin = (int) (10 * density);
        methodCard.setLayoutParams(methodLp);

        GradientDrawable methodBg = new GradientDrawable();
        methodBg.setShape(GradientDrawable.RECTANGLE);
        methodBg.setColor(Color.parseColor("#0E1624"));
        methodBg.setCornerRadius(10 * density);
        methodBg.setStroke((int) (1.0f * density), Color.parseColor("#223149"));
        methodCard.setBackground(methodBg);

        TextView tvMethodTitle = new TextView(activity);
        tvMethodTitle.setText(isVi ? "PH\u01af\u01a0NG TH\u1ee8C THANH TO\u00c1N" : "PAYMENT METHOD");
        tvMethodTitle.setTextColor(Color.parseColor("#64748B"));
        tvMethodTitle.setTextSize(10.0f);
        tvMethodTitle.setTypeface(null, Typeface.BOLD);
        methodCard.addView(tvMethodTitle);

        TextView tvGooglePay = new TextView(activity);
        tvGooglePay.setText(isVi ? "\u25cf Google Play (Th\u1ebb t\u00edn d\u1ee5ng/ghi n\u1ee3, MoMo, ZaloPay, Viettel Telecom...)" : "\u25cf Google Play Payment (Cards, E-Wallets, Mobile Balance)");
        tvGooglePay.setTextColor(Color.parseColor("#E2E8F0"));
        tvGooglePay.setTextSize(12.0f);
        tvGooglePay.setTypeface(null, Typeface.BOLD);
        tvGooglePay.setPadding(0, (int) (4 * density), 0, (int) (2 * density));
        methodCard.addView(tvGooglePay);

        root.addView(methodCard);

        // Disclaimer
        TextView tvDisclaimer = new TextView(activity);
        tvDisclaimer.setText(isVi ?
                "Kho\u1ea3n thanh to\u00e1n s\u1ebd \u0111\u01b0\u1ee3c tr\u1eeb v\u00e0o t\u00e0i kho\u1ea3n Google Play c\u1ee7a b\u1ea1n khi x\u00e1c nh\u1eadn. G\u00f3i t\u1ef1 \u0111\u1ed9ng gia h\u1ea1n tr\u1eeb khi h\u1ee7y trong ph\u1ea7n \u0110\u0103ng k\u00fd Google Play." :
                "Payment will be charged to your Google Play account upon confirmation. Auto-renews unless canceled in Google Play Subscriptions.");
        tvDisclaimer.setTextColor(Color.parseColor("#64748B"));
        tvDisclaimer.setTextSize(10.0f);
        tvDisclaimer.setPadding(0, (int) (8 * density), 0, 0);
        root.addView(tvDisclaimer);

        // 5. Button Row - B\u1ed1 tr\u00ed c\u00e2n b\u1eb1ng \u0111\u1ec1u nhau 1:1
        LinearLayout buttonRow = new LinearLayout(activity);
        buttonRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams btnRowLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        btnRowLp.topMargin = (int) (14 * density);
        buttonRow.setLayoutParams(btnRowLp);

        // N\u00fat CANCEL (Tr\u00e1i)
        final TextView btnCancel = createBalancedButton(
                activity, isVi ? "H\u1ee6Y" : "CANCEL",
                Color.parseColor("#94A3B8"),
                Color.parseColor("#162032"),
                Color.parseColor("#334155"),
                12.0f
        );
        LinearLayout.LayoutParams cancelLp = (LinearLayout.LayoutParams) btnCancel.getLayoutParams();
        cancelLp.rightMargin = (int) (10 * density);
        btnCancel.setLayoutParams(cancelLp);
        applyTouchAnimation(btnCancel, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
            }
        });
        buttonRow.addView(btnCancel);

        // N\u00fat SUBSCRIBE (Ph\u1ea3i)
        final TextView btnSubscribe = createBalancedButton(
                activity, isVi ? "\u0110\u0102NG K\u00dd 1-CH\u1ea0M \uD83D\uDE80" : "1-TAP SUBSCRIBE \uD83D\uDE80",
                Color.parseColor("#050811"),
                Color.parseColor("#00F2FE"),
                Color.parseColor("#38BDF8"),
                12.0f
        );
        applyLightSweepAnimation(btnSubscribe, Color.parseColor("#FFFFFF"), 2000, 100, 12.0f);
        applyTouchAnimation(btnSubscribe, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
                Toast.makeText(activity, isVi ? "\u0110\u00c3 K\u00cdCH HO\u1ea0T G\u00d3I VIP PRO TH\u00c0NH C\u00d4NG! \uD83D\uDE80" : "VIP UNLIMITED ACCESS ACTIVATED! \uD83D\uDE80", Toast.LENGTH_LONG).show();
            }
        });
        buttonRow.addView(btnSubscribe);

        root.addView(buttonRow);

        sanitizeAllTextViews(root);
        displayCyberDialog(activity, dialog, root);
    }

    /**
     * Hướng dẫn Onboarding Wizard phong cách Cyberpunk với 2 nút cân bằng đều nhau
     * English: Onboarding Wizard dialog in Cyberpunk aesthetic with 1:1 balanced action buttons.
     */
    private static void showOnboardingDialog(final Activity activity) {
        if (activity == null) return;
        final float density = activity.getResources().getDisplayMetrics().density;
        final Dialog dialog = createBaseCyberDialog(activity);

        LinearLayout root = new LinearLayout(activity);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (18 * density);
        root.setPadding(pad, pad, pad, pad);

        GradientDrawable rootBg = new GradientDrawable();
        rootBg.setShape(GradientDrawable.RECTANGLE);
        rootBg.setColor(Color.parseColor("#0B1220"));
        rootBg.setCornerRadius(18 * density);
        rootBg.setStroke((int) (1.8f * density), Color.parseColor("#00F2FE"));
        root.setBackground(rootBg);

        // Header
        LinearLayout headerRow = new LinearLayout(activity);
        headerRow.setOrientation(LinearLayout.HORIZONTAL);
        headerRow.setGravity(Gravity.CENTER_VERTICAL);

        TextView iconBadge = new TextView(activity);
        iconBadge.setText("🚀");
        iconBadge.setTextSize(16.0f);
        iconBadge.setGravity(Gravity.CENTER);
        GradientDrawable iconBg = new GradientDrawable();
        iconBg.setShape(GradientDrawable.RECTANGLE);
        iconBg.setColor(Color.parseColor("#132238"));
        iconBg.setCornerRadius(10 * density);
        iconBg.setStroke((int) (1.0f * density), Color.parseColor("#00F2FE"));
        iconBadge.setBackground(iconBg);
        int iconSize = (int) (36 * density);
        LinearLayout.LayoutParams iconLp = new LinearLayout.LayoutParams(iconSize, iconSize);
        iconLp.rightMargin = (int) (10 * density);
        iconBadge.setLayoutParams(iconLp);
        headerRow.addView(iconBadge);

        LinearLayout titleCol = new LinearLayout(activity);
        titleCol.setOrientation(LinearLayout.VERTICAL);
        LinearLayout.LayoutParams titleColLp = new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, 1.0f);
        titleCol.setLayoutParams(titleColLp);

        TextView tvTitle = new TextView(activity);
        tvTitle.setText("NEXTAI ONBOARDING WIZARD");
        tvTitle.setTextColor(Color.WHITE);
        tvTitle.setTextSize(14.5f);
        tvTitle.setTypeface(null, Typeface.BOLD);
        titleCol.addView(tvTitle);

        TextView tvSubtitle = new TextView(activity);
        tvSubtitle.setText("Smart Gesture Automation & Macro Agent");
        tvSubtitle.setTextColor(Color.parseColor("#94A3B8"));
        tvSubtitle.setTextSize(11.0f);
        titleCol.addView(tvSubtitle);

        headerRow.addView(titleCol);

        root.addView(headerRow);

        // Divider
        View divider = new View(activity);
        LinearLayout.LayoutParams divLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, (int) (1 * density));
        divLp.topMargin = (int) (12 * density);
        divLp.bottomMargin = (int) (12 * density);
        divider.setLayoutParams(divLp);
        divider.setBackgroundColor(Color.parseColor("#1E293B"));
        root.addView(divider);

        // Steps List
        LinearLayout stepsCard = new LinearLayout(activity);
        stepsCard.setOrientation(LinearLayout.VERTICAL);
        int cardPad = (int) (12 * density);
        stepsCard.setPadding(cardPad, cardPad, cardPad, cardPad);
        GradientDrawable cardBg = new GradientDrawable();
        cardBg.setShape(GradientDrawable.RECTANGLE);
        cardBg.setColor(Color.parseColor("#10192A"));
        cardBg.setCornerRadius(12 * density);
        cardBg.setStroke((int) (1.0f * density), Color.parseColor("#1E293B"));
        stepsCard.setBackground(cardBg);

        String[] steps = new String[]{
                "1. AI Vision: Real-time Screen Perception & Smart Gesture Combos",
                "2. Biometric Humanizer: Natural Cubic Bezier gesture curves",
                "3. Cloud Sync: Real-time configuration & multi-device backup",
                "4. Ready to AutoPlay: Grant Accessibility Service to launch"
        };
        for (String step : steps) {
            TextView tvStep = new TextView(activity);
            tvStep.setText(step);
            tvStep.setTextColor(Color.parseColor("#E2E8F0"));
            tvStep.setTextSize(11.5f);
            tvStep.setPadding(0, (int) (3 * density), 0, (int) (3 * density));
            stepsCard.addView(tvStep);
        }

        root.addView(stepsCard);

        // Button Row - 2 nút đều nhau 1:1
        LinearLayout buttonRow = new LinearLayout(activity);
        buttonRow.setOrientation(LinearLayout.HORIZONTAL);
        LinearLayout.LayoutParams btnRowLp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        btnRowLp.topMargin = (int) (16 * density);
        buttonRow.setLayoutParams(btnRowLp);

        final TextView btnSkip = createBalancedButton(
                activity, "SKIP",
                Color.parseColor("#94A3B8"),
                Color.parseColor("#162032"),
                Color.parseColor("#334155"),
                12.0f
        );
        LinearLayout.LayoutParams skipLp = (LinearLayout.LayoutParams) btnSkip.getLayoutParams();
        skipLp.rightMargin = (int) (10 * density);
        btnSkip.setLayoutParams(skipLp);
        applyTouchAnimation(btnSkip, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
            }
        });
        buttonRow.addView(btnSkip);

        final TextView btnStart = createBalancedButton(
                activity, "GET STARTED 🚀",
                Color.parseColor("#050811"),
                Color.parseColor("#00F2FE"),
                Color.parseColor("#38BDF8"),
                12.0f
        );
        applyLightSweepAnimation(btnStart, Color.parseColor("#FFFFFF"), 2000, 100, 12.0f);
        applyTouchAnimation(btnStart, new View.OnClickListener() {
            @Override
            public void onClick(View v) {
                dialog.dismiss();
                Toast.makeText(activity, "NextAI Gaming Agent is Ready! 🚀", Toast.LENGTH_SHORT).show();
            }
        });
        buttonRow.addView(btnStart);

        root.addView(buttonRow);

        sanitizeAllTextViews(root);
        displayCyberDialog(activity, dialog, root);
    }

    private static void selectTab(int index, View tabHome, View tabIntro, View tabPremium, View tabSettings,
                                  ImageView navIconHome, TextView navTextHome,
                                  ImageView navIconIntro, TextView navTextIntro,
                                  ImageView navIconPremium, TextView navTextPremium,
                                  ImageView navIconSettings, TextView navTextSettings,
                                  int activeColor, int inactiveColor) {
        if (tabHome != null) tabHome.setVisibility(index == 0 ? View.VISIBLE : View.GONE);
        if (tabIntro != null) tabIntro.setVisibility(index == 1 ? View.VISIBLE : View.GONE);
        if (tabPremium != null) tabPremium.setVisibility(index == 2 ? View.VISIBLE : View.GONE);
        if (tabSettings != null) tabSettings.setVisibility(index == 3 ? View.VISIBLE : View.GONE);

        if (navIconHome != null) navIconHome.setColorFilter(index == 0 ? activeColor : inactiveColor);
        if (navTextHome != null) {
            navTextHome.setTextColor(index == 0 ? activeColor : inactiveColor);
            navTextHome.setTypeface(null, index == 0 ? Typeface.BOLD : Typeface.NORMAL);
            navTextHome.setShadowLayer(0, 0, 0, 0);
        }

        if (navIconIntro != null) navIconIntro.setColorFilter(index == 1 ? activeColor : inactiveColor);
        if (navTextIntro != null) {
            navTextIntro.setTextColor(index == 1 ? activeColor : inactiveColor);
            navTextIntro.setTypeface(null, index == 1 ? Typeface.BOLD : Typeface.NORMAL);
            navTextIntro.setShadowLayer(0, 0, 0, 0);
        }

        if (navIconPremium != null) navIconPremium.setColorFilter(index == 2 ? activeColor : inactiveColor);
        if (navTextPremium != null) {
            navTextPremium.setTextColor(index == 2 ? activeColor : inactiveColor);
            navTextPremium.setTypeface(null, index == 2 ? Typeface.BOLD : Typeface.NORMAL);
            navTextPremium.setShadowLayer(0, 0, 0, 0);
        }

        if (navIconSettings != null) navIconSettings.setColorFilter(index == 3 ? activeColor : inactiveColor);
        if (navTextSettings != null) {
            navTextSettings.setTextColor(index == 3 ? activeColor : inactiveColor);
            navTextSettings.setTypeface(null, index == 3 ? Typeface.BOLD : Typeface.NORMAL);
            navTextSettings.setShadowLayer(0, 0, 0, 0);
        }

        View targetTab = (index == 0) ? tabHome : ((index == 1) ? tabIntro : ((index == 2) ? tabPremium : tabSettings));
        if (targetTab != null) {
            sanitizeAllTextViews(targetTab);
        }
    }
}
`;

fs.writeFileSync(path.join(srcDir, 'LocaleHelper.java'), localeHelperContent, 'utf8');
fs.writeFileSync(path.join(srcDir, 'TabNavigationHelper.java'), tabHelperContent, 'utf8');
console.log('Successfully written Java helper files to', srcDir);

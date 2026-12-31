package org.luminara.launcher;

import android.app.Activity;
import android.bluetooth.BluetoothAdapter;
import android.bluetooth.BluetoothManager;
import android.content.ActivityNotFoundException;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.hardware.camera2.CameraAccessException;
import android.hardware.camera2.CameraCharacteristics;
import android.hardware.camera2.CameraManager;
import android.media.AudioManager;
import android.net.Uri;
import android.net.wifi.WifiManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;

import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import java.util.Locale;

/**
 * Luminara Launcher (phase 1 : APK installable sur une ROM Android type
 * Evolution X / LineageOS pour Pixel 9 Pro caiman).
 *
 * Design original "Lumen Glass" : degrade sombre, cartes translucides,
 * pastilles verre. Aucun asset repris d'une autre interface.
 *
 * Limites connues en APK classique :
 * - le vrai centre de controle systeme et l'ecran de verrouillage vivent
 *   dans SystemUI : ici ce sont des panneaux internes au launcher.
 * - la navigation gestuelle "recents" (QuickStep) n'est pas reproduite :
 *   pour la ROM integree, partir d'un fork Launcher3/QuickStep.
 */
public class MainActivity extends Activity {

    private static final int COL_TEXT = Color.WHITE;
    private static final int COL_DIM = Color.argb(210, 196, 190, 220);
    private static final int COL_GLASS = Color.argb(52, 255, 255, 255);
    private static final int COL_GLASS_STRONG = Color.argb(235, 30, 24, 58);
    private static final int COL_ACCENT = Color.rgb(126, 134, 255);
    private static final int COL_RED = Color.rgb(232, 84, 84);

    private final Handler handler = new Handler(Looper.getMainLooper());
    private final List<View> appTiles = new ArrayList<>();
    private final List<String> appLabels = new ArrayList<>();

    private TextView clockBig;
    private TextView dateText;
    private TextView clockSmall;
    private TextView lockClock;
    private TextView lockDate;
    private LinearLayout gridBox;
    private FrameLayout controlPanel;
    private FrameLayout lockOverlay;

    private TextView tileTorch;
    private TextView tileWifi;
    private TextView tileBluetooth;
    private TextView tileAirplane;
    private TextView tileRotation;
    private SeekBar brightnessSeek;
    private SeekBar volumeSeek;

    private CameraManager cameraManager;
    private AudioManager audioManager;
    private boolean torchOn = false;
    private float lockStartY = 0f;

    private final Runnable clockRunnable = new Runnable() {
        @Override
        public void run() {
            updateClock();
            handler.postDelayed(this, 20000L);
        }
    };

    // ============================================================
    // cycle de vie
    // ============================================================
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        cameraManager = (CameraManager) getSystemService(Context.CAMERA_SERVICE);
        audioManager = (AudioManager) getSystemService(Context.AUDIO_SERVICE);
        setContentView(buildRoot());
        loadApps();
        updateClock();
        syncControlState();
        handler.postDelayed(clockRunnable, 20000L);
    }

    @Override
    protected void onResume() {
        super.onResume();
        updateClock();
        syncControlState();
    }

    @Override
    protected void onDestroy() {
        handler.removeCallbacks(clockRunnable);
        super.onDestroy();
    }

    // ============================================================
    // construction de l'interface
    // ============================================================
    private View buildRoot() {
        FrameLayout root = new FrameLayout(this);
        root.setBackground(gradientBg());

        LinearLayout content = new LinearLayout(this);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(22), dp(18), dp(22), dp(14));
        root.addView(content, match());

        content.addView(buildTopBar());
        content.addView(buildClockBlock());

        EditText search = buildSearch();
        LinearLayout.LayoutParams searchLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        searchLp.topMargin = dp(16);
        content.addView(search, searchLp);

        ScrollView scroll = new ScrollView(this);
        gridBox = new LinearLayout(this);
        gridBox.setOrientation(LinearLayout.VERTICAL);
        scroll.addView(gridBox, new ViewGroup.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        LinearLayout.LayoutParams scrollLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        scrollLp.topMargin = dp(18);
        content.addView(scroll, scrollLp);

        LinearLayout dock = buildDock();
        LinearLayout.LayoutParams dockLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        dockLp.topMargin = dp(10);
        content.addView(dock, dockLp);

        controlPanel = buildControlPanel();
        root.addView(controlPanel, match());

        lockOverlay = buildLockOverlay();
        root.addView(lockOverlay, match());

        return root;
    }

    private View buildTopBar() {
        LinearLayout bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);

        clockSmall = label("--:--", 16, COL_TEXT, true);
        bar.addView(clockSmall);

        View spacer = new View(this);
        bar.addView(spacer, new LinearLayout.LayoutParams(0, 1, 1f));

        TextView ccButton = pillButton("Centre de controle", COL_GLASS, COL_TEXT);
        ccButton.setOnClickListener(v -> showControl());
        LinearLayout.LayoutParams ccLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        ccLp.rightMargin = dp(10);
        bar.addView(ccButton, ccLp);

        TextView lockButton = pillButton("Verrouiller", COL_GLASS, COL_TEXT);
        lockButton.setOnClickListener(v -> showLock());
        bar.addView(lockButton);
        return bar;
    }

    private View buildClockBlock() {
        LinearLayout block = new LinearLayout(this);
        block.setOrientation(LinearLayout.VERTICAL);
        block.setGravity(Gravity.CENTER_HORIZONTAL);
        LinearLayout.LayoutParams blockLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        blockLp.topMargin = dp(26);
        block.setLayoutParams(blockLp);

        dateText = label("", 17, COL_DIM, false);
        dateText.setGravity(Gravity.CENTER);
        block.addView(dateText);

        clockBig = label("--:--", 64, COL_TEXT, true);
        clockBig.setGravity(Gravity.CENTER);
        block.addView(clockBig);
        return block;
    }

    private EditText buildSearch() {
        EditText search = new EditText(this);
        search.setHint("Rechercher une application");
        search.setSingleLine(true);
        search.setTextSize(16);
        search.setTextColor(COL_TEXT);
        search.setHintTextColor(Color.argb(170, 196, 190, 220));
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        search.setBackground(roundRect(COL_GLASS, dp(22)));
        search.setPadding(dp(18), dp(12), dp(18), dp(12));
        search.setOnEditorActionListener((v, actionId, event) -> {
            if (actionId == EditorInfo.IME_ACTION_SEARCH) {
                InputMethodManager imm = (InputMethodManager)
                        getSystemService(Context.INPUT_METHOD_SERVICE);
                if (imm != null) {
                    imm.hideSoftInputFromWindow(v.getWindowToken(), 0);
                }
                return true;
            }
            return false;
        });
        search.addTextChangedListener(new android.text.TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) {
                filterApps(s.toString());
            }
            @Override public void afterTextChanged(android.text.Editable s) { }
        });
        return search;
    }

    private LinearLayout buildDock() {
        LinearLayout dock = new LinearLayout(this);
        dock.setOrientation(LinearLayout.HORIZONTAL);
        dock.setBackground(roundRect(Color.argb(38, 255, 255, 255), dp(30)));
        dock.setPadding(dp(10), dp(10), dp(10), dp(8));

        PackageManager pm = getPackageManager();
        Intent dial = new Intent(Intent.ACTION_DIAL);
        Intent messages = new Intent(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_APP_MESSAGING);
        Intent gallery = new Intent(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_APP_GALLERY);
        Intent settings = new Intent(Settings.ACTION_SETTINGS);

        addDockItem(dock, "Telephone", iconForIntent(dial), v -> launchIntent(dial));
        addDockItem(dock, "Messages", iconForIntent(messages), v -> launchIntent(messages));
        addDockItem(dock, "Photos", iconForIntent(gallery), v -> launchIntent(gallery));
        addDockItem(dock, "Reglages", iconForIntent(settings), v -> launchIntent(settings));
        return dock;
    }

    private void addDockItem(LinearLayout dock, String title, Drawable icon,
                             View.OnClickListener click) {
        View tile = makeTile(icon, title, click);
        dock.addView(tile, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
    }

    // ---- tuile d'application (icone verre + libelle) ----
    private View makeTile(Drawable icon, String title, View.OnClickListener click) {
        LinearLayout tile = new LinearLayout(this);
        tile.setOrientation(LinearLayout.VERTICAL);
        tile.setGravity(Gravity.CENTER_HORIZONTAL);
        tile.setPadding(dp(4), dp(6), dp(4), dp(6));
        tile.setClickable(true);
        tile.setFocusable(true);
        tile.setOnClickListener(click);

        FrameLayout iconBox = new FrameLayout(this);
        iconBox.setBackground(oval(COL_GLASS));
        int iconSize = dp(58);
        iconBox.setLayoutParams(new LinearLayout.LayoutParams(iconSize, iconSize));
        if (icon != null) {
            ImageView img = new ImageView(this);
            img.setImageDrawable(icon);
            img.setScaleType(ImageView.ScaleType.FIT_CENTER);
            int pad = dp(11);
            img.setPadding(pad, pad, pad, pad);
            iconBox.addView(img, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        } else {
            TextView letter = label(title.substring(0, 1).toUpperCase(Locale.FRENCH),
                    24, COL_TEXT, true);
            letter.setGravity(Gravity.CENTER);
            iconBox.addView(letter, new FrameLayout.LayoutParams(
                    ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        }
        tile.addView(iconBox);

        TextView name = label(title, 11, COL_TEXT, false);
        name.setMaxLines(1);
        name.setEllipsize(android.text.TextUtils.TruncateAt.END);
        name.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams nameLp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        nameLp.topMargin = dp(5);
        tile.addView(name, nameLp);
        return tile;
    }

    // ============================================================
    // centre de controle (panneau interne au launcher)
    // ============================================================
    private FrameLayout buildControlPanel() {
        FrameLayout overlay = new FrameLayout(this);
        overlay.setVisibility(View.GONE);
        overlay.setOnClickListener(v -> hideControl());

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setBackground(roundRect(COL_GLASS_STRONG, dp(34)));
        panel.setPadding(dp(20), dp(18), dp(20), dp(18));
        panel.setOnClickListener(v -> { /* absorbe les clics */ });
        FrameLayout.LayoutParams panelLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        panelLp.setMargins(dp(14), dp(52), dp(14), 0);
        overlay.addView(panel, panelLp);

        LinearLayout titleRow = new LinearLayout(this);
        titleRow.setOrientation(LinearLayout.HORIZONTAL);
        TextView title = label("Centre de controle", 22, COL_TEXT, true);
        titleRow.addView(title);
        View spacer = new View(this);
        titleRow.addView(spacer, new LinearLayout.LayoutParams(0, 1, 1f));
        TextView close = pillButton("Fermer", COL_GLASS, COL_TEXT);
        close.setOnClickListener(v -> hideControl());
        titleRow.addView(close);
        panel.addView(titleRow);

        // rangee de tuiles 1
        LinearLayout row1 = new LinearLayout(this);
        row1.setOrientation(LinearLayout.HORIZONTAL);
        tileWifi = controlTile("Wi-Fi");
        tileWifi.setOnClickListener(v -> openWifiPanel());
        tileBluetooth = controlTile("Bluetooth");
        tileBluetooth.setOnClickListener(v -> launchIntent(
                new Intent(Settings.ACTION_BLUETOOTH_SETTINGS)));
        tileAirplane = controlTile("Mode avion");
        tileAirplane.setOnClickListener(v -> launchIntent(
                new Intent(Settings.ACTION_AIRPLANE_MODE_SETTINGS)));
        tileTorch = controlTile("Torche");
        tileTorch.setOnClickListener(v -> toggleTorch());
        row1.addView(tileWifi, tileLp());
        row1.addView(tileBluetooth, tileLp());
        row1.addView(tileAirplane, tileLp());
        row1.addView(tileTorch, tileLp());
        panel.addView(row1, rowWithTopMargin(row1, dp(16)));

        // rangee de tuiles 2
        LinearLayout row2 = new LinearLayout(this);
        row2.setOrientation(LinearLayout.HORIZONTAL);
        tileRotation = controlTile("Rotation auto");
        tileRotation.setOnClickListener(v -> toggleRotation());
        TextView tileLock = controlTile("Verrouiller");
        tileLock.setOnClickListener(v -> { hideControl(); showLock(); });
        TextView tileSettings = controlTile("Reglages");
        tileSettings.setOnClickListener(v -> launchIntent(
                new Intent(Settings.ACTION_SETTINGS)));
        TextView tileApps = controlTile("Applications");
        tileApps.setOnClickListener(v -> hideControl());
        row2.addView(tileRotation, tileLp());
        row2.addView(tileLock, tileLp());
        row2.addView(tileSettings, tileLp());
        row2.addView(tileApps, tileLp());
        panel.addView(row2, rowWithTopMargin(row2, dp(10)));

        // luminosite
        panel.addView(sectionLabel("Luminosite", dp(18)));
        brightnessSeek = new SeekBar(this);
        brightnessSeek.setMax(255);
        brightnessSeek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onStartTrackingTouch(SeekBar s) { }
            @Override public void onStopTrackingTouch(SeekBar s) { }
            @Override public void onProgressChanged(SeekBar s, int p, boolean fromUser) {
                if (!fromUser) return;
                if (Settings.System.canWrite(MainActivity.this)) {
                    try {
                        Settings.System.putInt(getContentResolver(),
                                Settings.System.SCREEN_BRIGHTNESS_MODE,
                                Settings.System.SCREEN_BRIGHTNESS_MODE_MANUAL);
                        Settings.System.putInt(getContentResolver(),
                                Settings.System.SCREEN_BRIGHTNESS, Math.max(10, p));
                    } catch (Exception ignored) { }
                } else {
                    openWriteSettings();
                }
            }
        });
        panel.addView(brightnessSeek);

        // volume
        panel.addView(sectionLabel("Volume", dp(8)));
        volumeSeek = new SeekBar(this);
        if (audioManager != null) {
            volumeSeek.setMax(audioManager.getStreamMaxVolume(AudioManager.STREAM_MUSIC));
            volumeSeek.setProgress(audioManager.getStreamVolume(AudioManager.STREAM_MUSIC));
        }
        volumeSeek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            @Override public void onStartTrackingTouch(SeekBar s) { }
            @Override public void onStopTrackingTouch(SeekBar s) { }
            @Override public void onProgressChanged(SeekBar s, int p, boolean fromUser) {
                if (fromUser && audioManager != null) {
                    audioManager.setStreamVolume(AudioManager.STREAM_MUSIC, p, 0);
                }
            }
        });
        panel.addView(volumeSeek);

        // eteindre / redemarrer (necessitent l'integration ROM pour fonctionner)
        LinearLayout powerRow = new LinearLayout(this);
        powerRow.setOrientation(LinearLayout.HORIZONTAL);
        TextView rebootBtn = pillButton("Redemarrer", COL_ACCENT, COL_TEXT);
        rebootBtn.setOnClickListener(v -> requestPowerAction(false));
        TextView offBtn = pillButton("Eteindre", COL_RED, COL_TEXT);
        offBtn.setOnClickListener(v -> requestPowerAction(true));
        powerRow.addView(rebootBtn, tileLp());
        powerRow.addView(offBtn, tileLp());
        panel.addView(powerRow, rowWithTopMargin(powerRow, dp(14)));

        return overlay;
    }

    private TextView sectionLabel(String text, int topMargin) {
        TextView t = label(text, 14, COL_DIM, true);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = topMargin;
        t.setLayoutParams(lp);
        return t;
    }

    private LinearLayout.LayoutParams rowWithTopMargin(LinearLayout row, int margin) {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = margin;
        return lp;
    }

    private LinearLayout.LayoutParams tileLp() {
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        lp.setMargins(dp(4), 0, dp(4), 0);
        return lp;
    }

    private TextView controlTile(String title) {
        TextView t = label(title, 13, COL_TEXT, true);
        t.setGravity(Gravity.CENTER);
        t.setBackground(roundRect(COL_GLASS, dp(22)));
        t.setPadding(dp(6), dp(18), dp(6), dp(18));
        t.setClickable(true);
        t.setFocusable(true);
        return t;
    }

    private void showControl() {
        syncControlState();
        controlPanel.setVisibility(View.VISIBLE);
        controlPanel.setAlpha(0f);
        controlPanel.setTranslationY(-dp(28));
        controlPanel.animate().alpha(1f).translationY(0f).setDuration(220).start();
    }

    private void hideControl() {
        if (controlPanel.getVisibility() != View.VISIBLE) return;
        controlPanel.animate().alpha(0f).translationY(-dp(28)).setDuration(180)
                .withEndAction(() -> controlPanel.setVisibility(View.GONE)).start();
    }

    // ============================================================
    // ecran de verrouillage visuel (interne au launcher)
    // ============================================================
    private FrameLayout buildLockOverlay() {
        FrameLayout overlay = new FrameLayout(this);
        overlay.setBackground(gradientBg());
        overlay.setVisibility(View.GONE);

        LinearLayout center = new LinearLayout(this);
        center.setOrientation(LinearLayout.VERTICAL);
        center.setGravity(Gravity.CENTER_HORIZONTAL);
        FrameLayout.LayoutParams centerLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        centerLp.topMargin = dp(180);
        overlay.addView(center, centerLp);

        lockDate = label("", 18, COL_DIM, false);
        lockDate.setGravity(Gravity.CENTER);
        center.addView(lockDate);

        lockClock = label("--:--", 92, COL_TEXT, true);
        lockClock.setGravity(Gravity.CENTER);
        center.addView(lockClock);

        TextView hint = label("Glissez vers le haut pour ouvrir", 15, COL_DIM, false);
        hint.setGravity(Gravity.CENTER);
        FrameLayout.LayoutParams hintLp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        hintLp.topMargin = dp(420);
        overlay.addView(hint, hintLp);

        overlay.setOnTouchListener((v, event) -> {
            switch (event.getAction()) {
                case MotionEvent.ACTION_DOWN:
                    lockStartY = event.getY();
                    return true;
                case MotionEvent.ACTION_MOVE:
                    float dy = event.getY() - lockStartY;
                    if (dy < 0) {
                        overlay.setTranslationY(dy);
                    }
                    return true;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    float upDy = event.getY() - lockStartY;
                    if (upDy < -dp(160)) {
                        hideLock();
                    } else {
                        overlay.animate().translationY(0f).setDuration(180).start();
                    }
                    return true;
                default:
                    return true;
            }
        });
        return overlay;
    }

    private void showLock() {
        updateClock();
        lockOverlay.setVisibility(View.VISIBLE);
        lockOverlay.setTranslationY(0f);
        lockOverlay.setAlpha(1f);
    }

    private void hideLock() {
        lockOverlay.animate().translationY(-dp(120)).alpha(0f).setDuration(200)
                .withEndAction(() -> {
                    lockOverlay.setVisibility(View.GONE);
                    lockOverlay.setTranslationY(0f);
                    lockOverlay.setAlpha(1f);
                }).start();
    }

    // ============================================================
    // chargement des applications
    // ============================================================
    private void loadApps() {
        PackageManager pm = getPackageManager();
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> infos = pm.queryIntentActivities(intent, 0);
        infos.sort((a, b) -> a.loadLabel(pm).toString()
                .compareToIgnoreCase(b.loadLabel(pm).toString()));

        LinearLayout row = null;
        int col = 0;
        int added = 0;
        for (ResolveInfo info : infos) {
            if (added >= 80) break;
            String pkg = info.activityInfo.packageName;
            if (pkg.equals(getPackageName())) continue;
            String title = info.loadLabel(pm).toString();
            Drawable icon = info.loadIcon(pm);
            View tile = makeTile(icon, title, v -> launchApp(info));
            appTiles.add(tile);
            appLabels.add(title.toLowerCase(Locale.FRENCH));

            if (row == null || col == 0) {
                row = new LinearLayout(this);
                row.setOrientation(LinearLayout.HORIZONTAL);
                col = 0;
            }
            row.addView(tile, new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
            col++;
            added++;
            if (col == 4) {
                gridBox.addView(row);
                row = null;
            }
        }
        if (row != null && col > 0) {
            gridBox.addView(row);
        }
    }

    private void filterApps(String query) {
        String q = query.trim().toLowerCase(Locale.FRENCH);
        for (int i = 0; i < appTiles.size(); i++) {
            boolean visible = q.isEmpty() || appLabels.get(i).contains(q);
            appTiles.get(i).setVisibility(visible ? View.VISIBLE : View.GONE);
        }
    }

    private void launchApp(ResolveInfo info) {
        ComponentName cn = new ComponentName(
                info.activityInfo.packageName, info.activityInfo.name);
        Intent intent = new Intent(Intent.ACTION_MAIN)
                .addCategory(Intent.CATEGORY_LAUNCHER)
                .setComponent(cn)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        launchIntent(intent);
    }

    private void launchIntent(Intent intent) {
        try {
            startActivity(intent);
            overridePendingTransition(android.R.anim.fade_in, android.R.anim.fade_out);
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, "Application indisponible", Toast.LENGTH_SHORT).show();
        } catch (SecurityException e) {
            Toast.makeText(this, "Action reservee a la ROM integree", Toast.LENGTH_SHORT).show();
        }
    }

    private Drawable iconForIntent(Intent intent) {
        try {
            ResolveInfo ri = getPackageManager().resolveActivity(intent, 0);
            if (ri != null) {
                return ri.loadIcon(getPackageManager());
            }
        } catch (Exception ignored) { }
        return null;
    }

    // ============================================================
    // etats du centre de controle
    // ============================================================
    private void syncControlState() {
        if (tileWifi != null) {
            boolean on = false;
            try {
                WifiManager wm = (WifiManager) getSystemService(Context.WIFI_SERVICE);
                on = wm != null && wm.isWifiEnabled();
            } catch (Exception ignored) { }
            tileWifi.setText(on ? "Wi-Fi\nActive" : "Wi-Fi\nCoupe");
        }
        if (tileBluetooth != null) {
            String state = "Bluetooth\nInconnu";
            try {
                BluetoothManager bm = (BluetoothManager) getSystemService(Context.BLUETOOTH_SERVICE);
                BluetoothAdapter adapter = bm != null ? bm.getAdapter() : null;
                if (adapter != null) {
                    state = adapter.isEnabled() ? "Bluetooth\nActive" : "Bluetooth\nCoupe";
                }
            } catch (Exception ignored) { }
            tileBluetooth.setText(state);
        }
        if (tileAirplane != null) {
            int on = 0;
            try {
                on = Settings.Global.getInt(getContentResolver(),
                        Settings.Global.AIRPLANE_MODE_ON, 0);
            } catch (Exception ignored) { }
            tileAirplane.setText(on == 1 ? "Mode avion\nActive" : "Mode avion\nCoupe");
        }
        if (tileTorch != null) {
            tileTorch.setText(torchOn ? "Torche\nActive" : "Torche\nEteinte");
        }
        if (tileRotation != null) {
            String state = "Rotation auto\nInconnue";
            try {
                int v = Settings.System.getInt(getContentResolver(),
                        Settings.System.ACCELEROMETER_ROTATION, 0);
                state = v == 1 ? "Rotation auto\nActive" : "Rotation auto\nCoupee";
            } catch (Exception ignored) { }
            tileRotation.setText(state);
        }
        if (brightnessSeek != null && Settings.System.canWrite(this)) {
            try {
                int b = Settings.System.getInt(getContentResolver(),
                        Settings.System.SCREEN_BRIGHTNESS, 128);
                brightnessSeek.setProgress(b);
            } catch (Exception ignored) { }
        }
        if (volumeSeek != null && audioManager != null) {
            volumeSeek.setProgress(audioManager.getStreamVolume(AudioManager.STREAM_MUSIC));
        }
    }

    private void toggleTorch() {
        if (cameraManager == null) {
            Toast.makeText(this, "Torche indisponible", Toast.LENGTH_SHORT).show();
            return;
        }
        String flashId = null;
        try {
            for (String id : cameraManager.getCameraIdList()) {
                Boolean hasFlash = cameraManager.getCameraCharacteristics(id)
                        .get(CameraCharacteristics.FLASH_INFO_AVAILABLE);
                if (Boolean.TRUE.equals(hasFlash)) {
                    flashId = id;
                    break;
                }
            }
            if (flashId == null) {
                Toast.makeText(this, "Aucun flash detecte", Toast.LENGTH_SHORT).show();
                return;
            }
            torchOn = !torchOn;
            cameraManager.setTorchMode(flashId, torchOn);
            tileTorch.setText(torchOn ? "Torche\nActive" : "Torche\nEteinte");
        } catch (CameraAccessException e) {
            torchOn = false;
            Toast.makeText(this, "Torche indisponible (camera utilisee ?)",
                    Toast.LENGTH_SHORT).show();
        }
    }

    private void toggleRotation() {
        if (!Settings.System.canWrite(this)) {
            openWriteSettings();
            return;
        }
        try {
            int cur = Settings.System.getInt(getContentResolver(),
                    Settings.System.ACCELEROMETER_ROTATION, 0);
            Settings.System.putInt(getContentResolver(),
                    Settings.System.ACCELEROMETER_ROTATION, cur == 1 ? 0 : 1);
        } catch (Exception ignored) { }
        syncControlState();
    }

    private void openWriteSettings() {
        try {
            Intent intent = new Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS,
                    Uri.parse("package:" + getPackageName()));
            startActivity(intent);
        } catch (Exception e) {
            Toast.makeText(this, "Parametre inaccessible", Toast.LENGTH_SHORT).show();
        }
    }

    private void openWifiPanel() {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                startActivity(new Intent(Settings.Panel.ACTION_WIFI)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
                return;
            }
        } catch (Exception ignored) { }
        launchIntent(new Intent(Settings.ACTION_WIFI_SETTINGS));
    }

    private void requestPowerAction(boolean shutdown) {
        // REBOOT / DEVICE_POWER sont des permissions signature|privileged :
        // en APK classique l'appel echoue proprement, il faut l'integration ROM.
        try {
            Intent intent = new Intent(shutdown
                    ? "android.intent.action.ACTION_REQUEST_SHUTDOWN"
                    : Intent.ACTION_REBOOT);
            intent.putExtra("shutdown", shutdown);
            startActivity(intent);
        } catch (Exception e) {
            Toast.makeText(this, shutdown
                    ? "Eteindre : necessite l'integration ROM"
                    : "Redemarrer : necessite l'integration ROM",
                    Toast.LENGTH_SHORT).show();
        }
    }

    // ============================================================
    // horloge
    // ============================================================
    private void updateClock() {
        Date now = new Date();
        String time = new SimpleDateFormat("HH:mm", Locale.FRENCH).format(now);
        String date = new SimpleDateFormat("EEEE d MMMM", Locale.FRENCH).format(now);
        if (clockBig != null) clockBig.setText(time);
        if (clockSmall != null) clockSmall.setText(time);
        if (lockClock != null) lockClock.setText(time);
        if (dateText != null) dateText.setText(date);
        if (lockDate != null) lockDate.setText(date);
    }

    // ============================================================
    // helpers graphiques
    // ============================================================
    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private FrameLayout.LayoutParams match() {
        return new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT);
    }

    private TextView label(String text, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(text);
        t.setTextSize(sp);
        t.setTextColor(color);
        if (bold) {
            t.setTypeface(Typeface.create("sans-serif-medium", Typeface.BOLD));
        }
        return t;
    }

    private TextView pillButton(String text, int fill, int textColor) {
        TextView b = label(text, 14, textColor, true);
        b.setGravity(Gravity.CENTER);
        b.setBackground(roundRect(fill, dp(24)));
        b.setPadding(dp(16), dp(10), dp(16), dp(10));
        b.setClickable(true);
        b.setFocusable(true);
        return b;
    }

    private GradientDrawable roundRect(int fill, int radiusPx) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.RECTANGLE);
        g.setColor(fill);
        g.setCornerRadius(radiusPx);
        g.setStroke(dp(1), Color.argb(70, 255, 255, 255));
        return g;
    }

    private GradientDrawable oval(int fill) {
        GradientDrawable g = new GradientDrawable();
        g.setShape(GradientDrawable.OVAL);
        g.setColor(fill);
        g.setStroke(dp(1), Color.argb(70, 255, 255, 255));
        return g;
    }

    private GradientDrawable gradientBg() {
        GradientDrawable g = new GradientDrawable(
                GradientDrawable.Orientation.TOP_BOTTOM,
                new int[]{Color.rgb(46, 28, 92), Color.rgb(24, 16, 54), Color.rgb(9, 7, 24)});
        g.setGradientType(GradientDrawable.LINEAR_GRADIENT);
        return g;
    }
}

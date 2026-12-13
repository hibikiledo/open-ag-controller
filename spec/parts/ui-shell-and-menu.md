# AG Controller 1.0.2 — application shell, shared widgets and menu

Scope: `main.qml`, the files directly in `view/`, and everything under `view/menu/`.
Source: QML extracted from the app's Qt resources (Qt 5.15, Qt Quick Controls 2). Simple mode (`view/simple/`) and Detail mode (`view/detail/`) are documented elsewhere; they appear here only where the shell hosts them.
Strings, images and fonts are in `strings.md` (same folder). UI text below is quoted as its `qsTr` source key unless stated; the text actually shown in each language is in the table there, and the English catalogue is **not** an identity mapping.

Conventions used below:

- Sizes are logical pixels (Qt device-independent pixels; on macOS 1 unit = 1 pt). Font sizes are Qt point sizes passed through `AGScreen.optimizePointSize(pt, 72)`, described in 4.1.
- Colours are `#rrggbb`, or `#aarrggbb` when they carry alpha (Qt order: alpha first). `#30000000` is black at 19 % opacity, `#60000000` 38 %, `#80000000` 50 %, `#40000000` 25 %, `#33000000` 20 %.
- "Safe area" margins (`AGScreen.safeAreaTop/Left/Right/BottomMargin`) are added to many offsets. They exist for iOS notches; their desktop values are not in the QML (presumed 0, see Open questions). Formulas below keep them as `safeTop`, `safeLeft`, `safeRight`, `safeBottom`.
- "Pressed overlay" means a rectangle of the stated colour drawn over the control only while the mouse button is held on it.
- Facts marked *(observed)* come from the owner's own preferences file (`defaults read com.com-yamaha-music.AGController`), not from the QML.

---

## 1. Window

### 1.1 Geometry and flags

| Property | Release build (`QML_DEBUG` false) | Debug build (`QML_DEBUG` true) |
|---|---|---|
| Title | `AG Controller` (literal, not translated) | same |
| Initial size | 375 × 720 | 320 × 568 (iPhone SE 1st-gen portrait) |
| Minimum size | 375 × 720 | 0 × 0 |
| Maximum size | 375 × 720 | 1000 × 1000 |
| Flags, macOS (`Qt.platform.os === "osx"`) | `Window \| WindowTitleHint \| WindowMinimizeButtonHint \| WindowCloseButtonHint \| CustomizeWindowHint` (title bar with close and minimise; no zoom/maximise button) | `Window` |
| Flags, iOS | `MaximizeUsingFullscreenGeometryHint \| Window` | same |
| Flags, other (Windows) | `Window` | same |

The window is therefore a fixed-size 375 × 720 portrait panel on the desktop. The source comment explains that min = max is set with literal numbers so that the OS cannot resize it either.

### 1.2 Positioning rule (run once at start-up)

```
target = the screen whose name == settings.lastScreenName, if any;
         otherwise the screen the window was created on
x = target.virtualX + (target.width  - 375) / 2        // 320 in debug
y = target.virtualY + (target.height - 720) / 2        // 568 in debug
if x < target.virtualX:            x = target.virtualX
if y < target.virtualY + 100:      y = target.virtualY + 100   // 40 (title bar) + 60 (task bar that might be at the top)
window.x = x; window.y = y
```

- `target.width/height` is the full screen size, not the available area, and there is no clamp on the right or bottom edge. On a screen less than 920 px high the window is pushed down by the `+100` rule and can extend past the bottom.
- The window position itself is not saved, only the screen name. When the window object is destroyed the app writes `settings.lastScreenName = screen.name`.
- *(observed)* On the owner's Mac the stored `lastScreenName` is the empty string even though the app has been used and other keys were saved, so in practice this write does not persist there and the window always opens centred on the default screen.

After positioning, `AGScreen.window = rootWindow` hands the window to the backend.

### 1.3 Close confirmation

Triggered by the window's close request (the title-bar close button; whether Cmd-Q and the Dock's Quit arrive the same way is Open question 9):

```
on closing:
    if not ConnectionWatcher.online:        -> allow the close (no prompt in demo/offline mode)
    else if settings.dontShowEndConfirmation: -> allow the close
    else:
        cancel the close
        show alert (AGAlert, section 4.2):
            title     = "Are you sure you want to exit?"
            message   = "The setting value will remain in the AG."
            left btn  = "Cancel"   -> just dismiss (checkbox state discarded)
            right btn = "Quit"     -> settings.dontShowEndConfirmation = checkbox state; Qt.quit()
            checkbox  = "Don't show again."   (unchecked each time the alert opens)
```

The "don't show again" choice is saved only when the user presses Quit.

### 1.4 Persisted settings

All use `Qt.labs.settings` `Settings {}` with no category, so every key is a top-level key in the macOS defaults domain `com.com-yamaha-music.AGController`. Values are written when the bound property changes.

Keys in this section's scope:

| Key (exact spelling) | Type | Default | Declared in | Meaning |
|---|---|---|---|---|
| `firstLunchFinished` (sic) | bool | `false` | `main.qml` | Set to `true` when the user presses NEXT on the EULA screen. The EULA screen is iOS-only, so **on macOS/Windows nothing in the QML ever sets it**; *(observed)* it is `0` on the owner's Mac. It gates the EULA fade-out and the start-up call to `FirebaseAnalyticsService.initialize()`. |
| `dontShowEndConfirmation` | bool | `false` | `main.qml` | Skip the quit confirmation (1.3). |
| `currentLanguage` | string | `""` | `main.qml` | Mirror of `YQLanguageSelector.currentLanguage` (`"en_US"`, `"ja_JP"`, `"zh_CN"`). Two-way: when the stored value loads/changes it is pushed into `YQLanguageSelector.currentLanguage`; when the selector changes, the new value is stored. Stays `""` until the selector emits a change, i.e. until the user picks a language in Settings *(observed: `""`)*. |
| `lastScreenName` | string | `""` | `main.qml` | Name of the screen the window was on at exit (1.2). |
| `modeButtonChecked` | bool | `false` | `view/NavigationBar.qml` | Alias of the navigation bar's `detailMode`: `false` = Simple mode, `true` = Detail mode. Restored at start-up, so the app reopens in the last mode. |
| `allowDataToBeSend` (sic) | bool | `true` | `view/menu/optout/OptoutView.qml` | Analytics opt-in switch on the Privacy screen. The `Settings` object exists only while that screen is instantiated (iOS only), so the key is absent on desktop *(observed: absent)*. |

Keys written by Simple mode (owned by that part; listed so the domain is complete): `vocalPitchSliderValue` (float, `VocalPitchArea`), `dynamicChecked`, `condenserChecked`, `headsetChecked` (bool, `MicrophoneArea`), `speechChecked`, `singChecked` (bool, `ContentArea`).

*(observed)* Stored value types on macOS: booleans are plist booleans, strings are plist strings, `vocalPitchSliderValue` is a float.

---

## 2. Launch flow

### 2.1 Order of events (from the QML)

1. The window is created with the size and flags in 1.1 and made visible.
2. Children are instantiated in this z-order (later = on top): `LayoutView` (everything the user normally sees), the root `AGAlert`, the `YQDeviceList` object (non-visual), `EULAView`.
3. `NavigationBar`'s `Settings` loads `modeButtonChecked`; the two content views are set to the stored mode with transitions disabled, so there is no cross-fade at start-up.
4. Window `Component.onCompleted`: position the window (1.2), set `AGScreen.window`, and if `firstLunchFinished` is true call `FirebaseAnalyticsService.initialize()`.
5. When `AGScreen.ready` changes: if the app is in Simple mode, `simple.recallPreset()` runs (Simple mode pushes its preset to the DSP); an analytics screen-view event is sent.
6. From here the UI is live. Device arrival/removal is reported asynchronously through `ConnectionWatcher` and `YQDeviceList` (2.4, 2.5).

### 2.2 Splash

`view/menu/SplashView.qml` exists but **no QML file instantiates it**. Whether the C++ side shows it (or whether it is an iOS-only leftover) cannot be told from the QML. Its content, in case it is wanted:

- Full-size canvas. Top half: vertical gradient `#ffffff` (top) → `#e5e5e5` (middle of the view). Bottom half: vertical gradient `#606468` → `#24282a`.
- A horizontal band 50 px high, `#282828`, centred on the vertical middle.
- A 4 px line 6 px above the band, horizontal gradient `#f0c2c2` → `#faedd9` (centre) → `#f0c2c2`; a 4 px line 6 px below the band, `#404040` → `#c0c0c0` (centre) → `#404040`.
- `logo_yamaha.svg` 20 px high at top-left, margins 14 + safeTop / 14 + safeLeft.
- `logo_AG.svg` 42 px high, centred in the view (so it sits on the dark band).
- "(C) 2021 Yamaha Corporation", `Copyright` text style (12 pt, `#eeeeee`), centred horizontally, 12 + safeBottom above the bottom edge.
- No timer or dismissal logic in the file.

### 2.3 EULA screen (`EULAView`) — iOS only

- Visible only when `Qt.platform.os === "ios"` **and** its opacity is not 0. Opacity is `1` while `firstLunchFinished` is false and animates to `0` over 500 ms (linear) once it becomes true. On macOS and Windows the item is never visible and never intercepts input.
- It covers the whole window and swallows all mouse/touch input underneath.
- Layout: upper 70 % of the height shows `splash_upper_back.svg`, lower 30 % shows `splash_lower_back.svg` (both stretched).
  - Yamaha logo, 20 px high, 14 px from the top and left of the safe area.
  - Below it (20 px gap; side margins 16; bottom margin 20) two stacked groups, each with 8 px spacing:
    1. Title "End User License Agreement" (`EULATitle`: 14 pt bold black); a wrapped sentence containing a hyperlink (`EULAMessage`: 13 pt black); a centred checkbox "I agree".
    2. Title "Privacy Policy"; sentence with hyperlink; checkbox "I agree".
  - In landscape (`AGScreen.orientation === AGScreen.Landscape`) each group's sentence and checkbox sit side by side (1 row × 2 columns) and group spacing drops to 2.
  - NEXT button in the lower panel: 120 × 32, horizontally centred, top offset = 15 % of the lower panel's height; transparent with a 1 px white border, radius 4; label "NEXT" (`EULANextButtonTitle`: 15 pt white); pressed overlay `#60000000`. Enabled only when both checkboxes are ticked; 30 % opacity while disabled.
  - Copyright line as in the splash.
- Text language follows the **system locale** (`Qt.locale().name === "ja_JP"` → Japanese, otherwise English), not the in-app language. Exact strings are in `strings.md` 1.5.
- Links open in the external browser:

  | Link | System locale ja_JP | Other |
  |---|---|---|
  | EULA (iOS) | `https://www.yamaha.com/ja/apps_docs/apps_pa/pa_EULA_apple200130.html` | `https://www.yamaha.com/en/apps_docs/apps_pa/pa_EULA_apple200130.html` |
  | Privacy policy (iOS) | `https://www.yamaha.com/ja/apps_docs/apps_common/common_PP_3-20190805.html` | `https://www.yamaha.com/en/apps_docs/apps_common/common_PP_fb-20190820.html` |
  | Either link, non-iOS | `https://www.google.com` (placeholder; unreachable in practice because the view is never shown off iOS) | same |

- NEXT: sets `firstLunchFinished = true` (which fades the view out), calls `FirebaseAnalyticsService.initialize()`, sends a screen-view event, and sends a device-connected event if a device is online.

### 2.4 Online / offline and the "no device" experience

`ConnectionWatcher.online` is the single source of truth. There is **no blocking "connect your device" screen**: with no device the whole UI stays usable as a demo.

| Aspect | Offline (demo) | Online |
|---|---|---|
| Navigation bar | A "DEMO" badge appears left of the model name. | Badge hidden. |
| Model name in the bar | A drop-down (2.6) lets the user choose which model to simulate: AG01, AG03 or AG06. Initial selection is index 2 (AG06). | Shows the connected model (index 0 if `connectedAG01`, 1 if `connectedAG03`, 2 if `connectedAG06`); the drop-down is disabled. |
| Closing the window | No confirmation. | Confirmation alert (1.3) unless suppressed. |
| Menu → firmware row | Shows `"Firmware: " + ConnectionWatcher.firmwareVersion` (value when offline unknown). | Device firmware version. |
| Transition offline → online | — | If the app is in **Simple** mode, parameter `YQParamID.PARAM_CH1_CompEqOn` is forced to `true`. An analytics device-connected event is sent. The title switches to the connected model. |
| Transition online → offline | The title keeps showing the last connected model and becomes selectable again. `setDemoModelName` is **not** called at this moment (it is only called when the selected index changes while offline). | — |

Other parts of the UI also read `ConnectionWatcher` (for example the Sound Check button refuses to open offline); those are covered in the Simple/Detail parts.

Model-dependent switches used by the shell:

| Flag | Effect in the shell |
|---|---|
| `ConnectionWatcher.connectedAG01` | Hides the "Assignable foot switch" section in Settings; selects the AG01 user-guide URL. |
| `ConnectionWatcher.connectedAG1st` (first-generation AG03/AG06) | Removes the "User Guide" row from the menu; disables the foot-switch section and overlays "AG MK2 Only". |

### 2.5 Hash-mismatch alert and `requestConnection`

`main.qml` owns one `YQDeviceList` object. When it emits `hashMismatched(modelName)`:

```
short = AGProductInfo.convertToShortModelName(modelName)
alert.open(
    title   = tr("title front") + short + tr("title back"),
    message = tr("Application must overwrite the configuration."),
    one button: "OK"  ->  deviceList.requestConnection()
)
```

- Effective title: en_US `The configuration is different from your "<short>"`; ja_JP ` <short>本体の設定がアプリの設定と異なります。`; zh_CN `当前软件设置与“<short>”不一致`.
- The alert is modal with a single OK button and cannot be dismissed any other way (4.2), so the user's only choice is to accept.
- Inference: the backend found a device whose stored configuration (identified by a hash) differs from the app's current state and paused before going online. `requestConnection()` tells it to proceed, and proceeding means the app's parameter set is written to the device. When the hashes match, the connection presumably completes without any QML involvement. The exact meaning of the hash and what is transferred must be confirmed in the binary.

### 2.6 Device (model) selection: `ModelNameDropdownList`

A combo box used as the navigation bar title.

- Entries, in order: `convertToShortModelName(AGProductInfo.AG01.modelName)`, same for `AG03`, same for `AG06` (three items, built once).
- Closed state: just the current text, `NavigationBarTitle` style (23 pt bold), centred, no elision, no arrow indicator and no background. Colour `#000000` in light style (Simple mode) or `#ffffff` in dark style (Detail mode). Whole control at 30 % opacity while pressed.
- Popup list: 120 px wide, horizontally centred under the title, starting 1 px below it; white with radius 8 (dark style: `#808080`); the rest of the window is dimmed with `#40000000`; fades in and out over 200 ms. Clicking outside or pressing Esc closes it (default combo-box behaviour). The list does not scroll.
- Rows: 120 px wide, height = 1.5 × the control's height; text 23 pt bold centred, black (dark style: white). The highlighted row (hover / keyboard / current on open) has background `#d0d0d0` (dark style `#484848`); the first row's highlight has rounded top corners and the last row's rounded bottom corners (radius 8). Pressed overlay `#33000000` with the same corner rounding.
- Behaviour wired in `NavigationBar`:
  - Enabled only while offline.
  - On any change of the selected index **while offline**: `ConnectionWatcher.setDemoModelName(m)` with `m = AGProductInfo.AG01.modelName` (index 0), `AGProductInfo.AG03.modelName` (1) or `AGProductInfo.AG06.modelName` (2).
  - On `online`, `connectedAG01`, `connectedAG03` or `connectedAG06` changing, and once at creation: if online, set the index from the connected model (2.4); if offline, leave it alone.
- The demo selection is not persisted; each launch starts at AG06.

---

## 3. Navigation

### 3.1 `LayoutView` — the root layout

Fills the window. Children, bottom to top:

| Layer | Geometry | Initial | Notes |
|---|---|---|---|
| `NavigationBar` | top edge, full width, height 44 + safeTop | — | 3.2 |
| `SimpleModeView` | below the bar to the bottom | opacity 1 | Hidden (`visible = false`) whenever its opacity is 0. |
| `DetailOverview` | same rectangle | opacity 0 | Same rule. |
| `MenuView` | **entire window, covering the navigation bar** | opacity 0 | Same rule; 3.3. |

Mode switch (driven by `navigationBar.detailMode`, persisted as `modeButtonChecked`):

- Simple: `simple.opacity = 1`, `detail.opacity = 0`. Detail: the reverse.
- Transition: both opacities animate linearly over 200 ms (a cross-fade). The transition is disabled until the navigation bar's settings have loaded, so the restored mode appears instantly at launch.
- When `detailMode` becomes true: `detail.updateUI()` (Detail controls re-read every parameter).
- When `detailMode` becomes false: `simple.recallPreset()` (Simple mode re-applies its preset to the device; this is why leaving Detail mode asks for confirmation).

Portrait vs landscape: `LayoutView`, `NavigationBar` and the menu have **no orientation-dependent layout**; they only add the safe-area margins. Orientation (`AGScreen.orientation`, values `AGScreen.Portrait` / `AGScreen.Landscape`) is consumed inside `EULAView` (2.3) and inside the Simple and Detail views. On the desktop the window is fixed at 375 × 720, so the app is always in the portrait arrangement unless the backend says otherwise.

Other responsibilities of `LayoutView`:

| Trigger | Action |
|---|---|
| Repeating timer, 50 ms, always running | `detail.updateMeter()` then `simple.updateMeter()` — the 20 Hz meter refresh for the whole app (4.3). |
| `YQSystemEvent.presetRecalled` | If in Detail mode `detail.updateUI()`, else `simple.updateUI()`. Only the visible mode is refreshed (source comment: to avoid a visible freeze in Simple mode; Detail is refreshed when it is next entered). Background: loading a preset or console file changes many parameters without emitting per-parameter change signals, so the UI must be refreshed in bulk. |
| `YQSystemEvent.consoleFileLoaded` | If in Simple mode, force `detailMode = true` (which also triggers the Detail refresh and the cross-fade). Then `simple.updateUI()` and `detail.updateUI()`. |
| `ConnectionWatcher.online` becomes true while in Simple mode | Set parameter `PARAM_CH1_CompEqOn` to `true`. |
| `SimpleModeView.parameterChanged` (one of its three selectors changed) | If the bar is in the Simple state, `simple.recallPreset()`. |
| `AGScreen.ready` changes | If in Simple mode, `simple.recallPreset()`. |
| Navigation bar menu button | `menu.opacity = 1` (fades in over 200 ms). |
| Menu close button | `menu.opacity = 0` (fades out over 200 ms). |

`MenuView` receives `simpleMode = (bar state is Simple)`, which only affects the wording of the console-file load confirmation.

### 3.2 `NavigationBar`

Height 44 below a strip of height safeTop. Everything is vertically centred in the 44 px bar.

Public interface: `property bool detailMode` (default false; the app's mode), `signal menuButtonClicked`, `readonly property bool settingsLoaded`, `readonly string stateSimple = "Simple"`, `stateDetail = "Detail"`, and `state` equal to one of those two.

| Element | Geometry | Appearance | Behaviour |
|---|---|---|---|
| Menu button (hamburger) | Left edge + safeLeft, 60 wide, full bar height | Icon 30 × 20 centred: three horizontal lines from x = 3.9 to x = 26.1 at y = 3.9, 10.0 and 16.1, stroke 2.6 with round caps. Whole button at 30 % opacity while pressed. | Click → `menuButtonClicked` (opens the menu). |
| DEMO badge | 36 × 18, 8 px to the left of the title | 1 px border, radius 3, text "DEMO" (`NavigationBarDemoTitle`, 10 pt) centred | Visible only while offline. Not interactive. |
| Title | Centred in the bar | `ModelNameDropdownList` (2.6) | Model selection while offline. |
| Mode button | Right edge, width 78 + safeRight, height 30 | See below. Whole button at 60 % opacity while pressed. | Click in Simple mode → `detailMode = true` immediately. Click in Detail mode → confirmation alert; on accept `detailMode = false`. |

Mode button drawing (button rectangle `w × 30`, origin top-left):

- Label: 13 pt (`SimpleDetailSwitchingButtonTitle`), right-aligned, ending 8 px before the arrow. It names the **destination**: "Detail" while in Simple mode, "Simple" while in Detail mode (literals, not translated).
- Arrow: filled right-pointing triangle 7 wide × 8 high, vertices (0,0), (7,4), (0,8), its right edge 8 + safeRight from the button's right edge.
- Background in Simple mode: polygon (17,0) → (w,0) → (w,30) → (8,30) → (8,9) — i.e. a rectangle starting at x = 8 with its top-left corner cut off by a 9 px chamfer.
- Background in Detail mode: rectangle from x = 15 to w with a full semicircle (radius 15) on its left end.

Confirmation when leaving Detail mode: alert title key `The Preset setting value changes. Are you sure?` (en_US text: "CH1 and reverb settings will be changed. Is it OK?"), empty message, buttons "Cancel" / "OK". OK → `detailMode = false`.

Colours per state:

| Element | Simple state | Detail state |
|---|---|---|
| Safe-area strip above the bar | `#a0a0a0` | `#000000` |
| Bar background | `#ffffff` | `#000000` |
| Hamburger lines | `#000000` | `#ffffff` |
| DEMO badge fill / border / text | `#ffffff` / `#000000` / `#000000` | `#000000` / `#ffffff` / `#ffffff` |
| Title text and drop-down | light style (black text, white list) | dark style (white text, `#808080` list) |
| Mode button background / label / arrow | `#000000` / `#ffffff` / `#ffffff` | `#ffffff` / `#000000` / `#000000` |

Transition between states: the strip and bar background colours animate over 100 ms; everything else switches instantly. Disabled until settings have loaded.

### 3.3 Menu container: `MenuView` and `AGNavigationControllerView`

`MenuView` is an opaque black full-window layer that blocks all input to what is underneath and hosts one navigation controller whose root screen is `RootView`. It exposes `simpleMode` (forwarded to `RootView`) and `closeButtonClicked`.

`AGNavigationControllerView` imitates an iOS navigation controller (the source comment says so):

- Layout: black strip of height safeTop; black bar 44 high; below it a `#3f3f3f` background and a stack of screens filling the rest.
- Bar title: centred, `MenuNavigationBarMainTitle` (16 pt bold `#ffffff`), text = the current screen's `barTitle`.
- Left slot (72 wide, starting at safeLeft):
  - Stack depth 1 → **close button**: white "×" 22 × 22, stroke 2, 16 px from the left; click → `closeButtonClicked` (menu fades out).
  - Depth > 1 → **back button**: white "<" chevron 12 × 16, stroke 2, 8 px from the left, followed 2 px later by the previous screen's `barTitle` in `MenuNavigationBarBackTitle` (16 pt `#aaaaaa`); click → pop one screen.
  - Both have a `#60000000` pressed overlay over the 72 × 44 slot.
- Right slot (72 wide, ending at safeRight): empty unless the current screen supplies a `rightButtonItem`, which is then placed there filling the slot. Only the console-file screen does (Edit/Done).
- API: `rootView` (the first screen), `push(itemOrComponent)`, `pop()`, signal `closeButtonClicked`. On every change of the current screen the controller stores itself in the screen's `navigationControllerView`, refreshes the title and back title, and installs or clears the right button.
- Titles are refreshed when `YQLanguageSelector.currentLanguage` changes, so a language switch updates the bar immediately.
- Push/pop animation: not specified in the app's QML, so it is the Qt Quick Controls 2 `StackView` default of the style in use. For the Default style in Qt 5.15 that is a horizontal slide over 400 ms with `OutCubic` easing (new screen enters from the right on push; on pop the old one leaves to the right). Which style the binary selects is an open question.
- Because the close button only exists at depth 1, the menu can only be closed from the root list; reopening it always shows the root list.

`AGNavigationItem` is the base of every menu screen: an item that blocks input to what is behind it, with `navigationControllerView` (set by the controller), `barTitle` (string) and `rightButtonItem` (optional button).

### 3.4 Menu root list (`RootView`)

Bar title: "Menu". A vertically scrolling list, 16 px top margin, safeBottom bottom margin, 1 px spacing between rows, thin scrollbar (4.4) inset 4 px from the right when the content overflows.

Rows in order:

| # | Type | Label | Kind | Action |
|---|---|---|---|---|
| 1 | `ConsoleFiles` | "Console Files" | navigation row | Push the console-file screen (3.6), passing `simpleMode`. |
| 2 | `Settings` | "Settings" | navigation row | Push the settings screen (3.5). |
| 3 | `Space` | — | 12 px gap | — |
| 4 | `UserGuide` | "User Guide" | external-link row | Open `https://manual.yamaha.com/pa/live_streaming/ag01/` if `ConnectionWatcher.connectedAG01`, else `https://manual.yamaha.com/pa/live_streaming/ag03_06/`, in the system browser. **Row removed while `ConnectionWatcher.connectedAG1st` is true** and re-inserted at this position when it becomes false. |
| 5 | `License` | "License" | navigation row | Push the licence screen (3.8). |
| 6 | `Space` | — | 12 px gap | — |
| 7 | `Privacy` | "Privacy" | navigation row | Push the opt-out screen (3.9). **iOS only**: on every other OS this row and the gap after it are deleted at start-up. |
| 8 | `Space` | — | 12 px gap | (deleted with row 7 off iOS) |
| 9 | `AppVersion` | `"AG Controller: V" + Qt.application.version` | info row | none. `main()` sets the application version to `"1.0.4"` (`app-services.md` §7), so the row reads "AG Controller: V1.0.4" although the bundle is 1.0.2. |
| 10 | `FirmVersion` | `"Firmware: " + ConnectionWatcher.firmwareVersion` | info row | none. Offline the value is `"---"`; online it is the device's 8-character main version (`app-services.md` §1.5). |
| 11 | `Space` | — | 12 px gap | — |
| 12 | `Copyright` | "(C) 2021 Yamaha Corporation" | info row | none |

Row appearance:

- Navigation row: full width, 60 high, background `#1f1f1f`; label `MenuListItemTitle` (17 pt `#ffffff`) left-aligned at 18 + safeLeft, vertically centred; a `#aaaaaa` ">" chevron 12 × 16 (stroke 2) vertically centred, 20 + safeRight from the right edge; pressed overlay `#30000000`.
- External-link row: same, but the chevron is replaced by `icon_launch.svg` at 16 × 16 tinted `#aaaaaa`, same position.
- Info row: 26 high, no background, not clickable, label in the same 17 pt white style but **right-aligned** 18 + safeRight from the right edge, no chevron.
- Gap: an invisible 12 px row (so the visible gap between groups is 12 + 2 × 1 px spacing).

Row labels 1, 2, 4, 5, 7 are translated in context `RootView`; rows 9, 10, 12 are literals.

### 3.5 Settings (`SettingView`)

Bar title: "Settings". Background `#3f3f3f`. Vertically scrollable, 16 px top margin, scrollbar inset 4 px. Two sections, each built from `SettingListLayout` (4.9): a section title, then a block of single-choice rows with a white check mark on the selected one. Row text starts 18 + safeLeft from the left; the check mark ends 18 + safeRight from the right.

**Section 1 — "Language"**

| Row index | Label key | Label shown (en_US / ja_JP / zh_CN catalogue) | Value written |
|---|---|---|---|
| 0 | "English" | `English / English` · `English / 英語` · `English / 英语` | `YQLanguageSelector.currentLanguage = "en_US"` |
| 1 | "Japanese" | `日本語 / Japanese` · `日本語 / 日本語` · `日本語 / 日语` | `"ja_JP"` |
| 2 | "Chinese" | `简体中文 / Chinese, Simplified` · `简体中文 / 簡体中国語` · `简体中文 / 简体中文` | `"zh_CN"` |

- On entry the selected row is derived from `YQLanguageSelector.currentLanguage` (`en_US` → 0, `ja_JP` → 1, `zh_CN` → 2; any other value is a programming error and leaves nothing selected).
- Tapping a row applies the language immediately; there is no confirmation and no restart. `main.qml` stores the new value in `currentLanguage` (1.4).
- The three labels are list-element values, which Qt translates once when the list is built. After switching language they should therefore keep the old language's wording until the screen is left and re-entered, while the section title, bar titles and the rest of the app update at once (expected from Qt semantics; not verified on the running app).

**Section 2 — "Assignable foot switch"** (16 px below section 1)

| Row index | Label (literal, untranslated) | Value written |
|---|---|---|
| 0 | `REVERB` | parameter `YQParamID.PARAM_FootSwitchFunction` = 0 |
| 1 | `CH 1 MUTE ON/OFF` | parameter `YQParamID.PARAM_FootSwitchFunction` = 1 |

- Hidden entirely when `ConnectionWatcher.connectedAG01` (and then not counted in the scroll height).
- Selected row = the parameter's current value, read on entry and updated whenever the parameter changes. Tapping a row writes the row index to the parameter. (Because the write is tied to the selection changing, entering the screen or a device-side change also writes the same value back once.)
- Disabled when `ConnectionWatcher.connectedAG1st`: title and rows drop to 50 % opacity, the check mark is hidden, rows do not respond, and a badge is drawn over the section: 240 × 40, radius 8, `#8e8e8e`, centred in the section and shifted 14 px down, text "AG MK2 Only" (`MenuAssignableFootSwitchDisabledMessage`: 16 pt `#000000`).

There are no other settings rows.

### 3.6 Console files (`ConsoleFileView`)

A "console file" is a user scene: a named snapshot of the mixer state kept by the app. All storage is behind `ConsoleFileListModel`; the QML only lists entries and calls four methods. This screen **is live in 1.0.2**: `view/menu/consolefile/ConsoleFileView.qml` line 59 instantiates `ConsoleFileListModel`, and the screen is pushed from the first row of the menu (3.4). The statement in `presets-and-scenes.md` 4.11 that no QML references the model is incorrect; its description of the model's methods matches the calls below (see 8.1 for what they do).

Bar title: "Console Files". Background `#3f3f3f`.

**List.** Model: one `ConsoleFileListModel` instance created with the screen. Roles used: `labelName` (display name), `dateTime` (pre-formatted string), plus the row index. 16 px top margin; bottom margin 8 + 60 + safeBottom so the last row clears the add button; 1 px spacing; scrollbar inset 4 px. Rows are 60 high, background `#1f1f1f`, pressed overlay `#30000000`:

- Name: `MenuListItemTitle` (17 pt `#ffffff`), left at 12 + safeLeft, elided on the right, ending 8 px before the date.
- Date: `MenuListDate` (13 pt, `#dddddd`), right-aligned 12 + safeRight from the right edge. (The row also assigns `#ffffff` inline; under Qt's state rules the style's `#dddddd` takes precedence. This is the only place in the shell where the two disagree; confirm by sampling a pixel if the exact grey matters.)
- Row add / remove / reflow animations: fade in 200 ms, fade out 200 ms, neighbours slide to their new position in 200 ms.

**Bar button "Edit" / "Done".** Shown in the bar's right slot only while the list has at least one entry; `MenuNavigationBarBackTitle` style (16 pt `#aaaaaa`), centred in the 72 × 44 slot, pressed overlay `#60000000`. It toggles edit mode; the label reads "Done" while edit mode is on. If the list becomes empty, edit mode is switched off.

**Edit mode.** Each row gains a delete button on its left: a 45 × 60 hit area containing a 20 px red (`#ff2020`) disc with a white horizontal bar (10 px long, 2 px thick), pressed overlay `#30000000` on the disc. Outside edit mode the button is parked just off the left edge. Entering/leaving edit mode slides the button to x = safeLeft and moves the name's left margin to 49 (= 4 + 45), over 200 ms with `OutQuad` easing.

**Flows and backend calls**

| User action | Preconditions | What happens | Backend call |
|---|---|---|---|
| Tap the round "+" button | fewer than 9 entries | Opens the name editor (3.7) titled "Add" with an empty field. Done → editor closes, then save. Cancel → editor closes. | `listModel.save(inputText)` |
| Tap "+" | 9 entries already | Alert, title "Unable to create a Console File", message "The number of Console Files that can be created is 9.", single OK button. | none |
| Tap a row | not in edit mode | Alert, title "Load the selected file?", message "You will be forced to switch to the Detail screen." if the app is in Simple mode, else "You will be forced."; buttons "Cancel" / "Load". (en_US texts: message "It will overwrite the configuration of your AG and the app will be switched to the Detail mode." in Simple mode, a blank message in Detail mode; accept button "YES".) Accept → load. | `listModel.load(index)` |
| Tap a row | edit mode | Opens the name editor titled "Rename", pre-filled with the row's `labelName`. Done → editor closes, then rename. | `listModel.rename(inputText, index)` — note the argument order: new name first |
| Tap a row's red delete button | edit mode | The entry is deleted **immediately, with no confirmation**. | `listModel.remove(index)` |

After `load`, the backend is expected to emit `YQSystemEvent.consoleFileLoaded`, on which `LayoutView` switches to Detail mode and refreshes both views (3.1). The menu stays open on the console-file screen; the user closes it manually.

**Limits and naming rules as far as the QML defines them**

- Maximum 9 console files, enforced only in the UI by comparing the list count with 9 before opening the Add editor.
- No name validation of any kind in the QML: no length limit, no character filter, empty names and duplicate names are passed straight to `save` / `rename`. Whatever rules exist are in `ConsoleFileListModel` (Open questions).
- The list order, the date format and what `dateTime` denotes (creation or modification) come from the model.

**"+" button.** 52 px white disc, 20 + safeRight from the right and 20 + safeBottom from the bottom of the screen, with a black "+" 20 × 20 (stroke 2, round caps) centred; pressed overlay `#30000000`; drop shadow offset (3, 3), blur radius 8, colour `#80000000`.

### 3.7 Name editor (`FileNameEditView`)

Shown inside a full-window popup above everything else (including the menu's bar); the popup fades in and out over 200 ms and gives the text field keyboard focus as soon as it has opened. It is non-modal with no dimming. Qt's default close policy (Esc, press outside) is left in place: pressing outside is impossible because the popup covers the window, and if Esc reaches it the popup closes without emitting either signal (not verified on the running app).

Interface: `titleText` (bar title), `inputText` (the field's text, read/write), signals `canceled` and `confirmed`, method `forceActiveFocusToTextField()`.

| Element | Geometry | Appearance | Behaviour |
|---|---|---|---|
| Background | whole view | `#3f3f3f` | — |
| Bar | safeTop strip + 44 high | `#000000` | — |
| Title | centred in the bar | `NavigationBarTitle` (23 pt bold), `#ffffff`; "Add" or "Rename" | — |
| Cancel | left, 72 × 44, starting at safeLeft | "Cancel", 16 pt `#aaaaaa`, 12 px from the left; pressed overlay `#60000000` | emits `canceled` |
| Done | right, 72 × 44, ending at safeRight | "Done", 16 pt `#aaaaaa`, right-aligned 12 px from the right; pressed overlay `#60000000` | emits `confirmed` |
| Text field | 40 px below the bar, 40 px side margins, 40 high | background `#606060` radius 4; text `#ffffff`, 16 pt in the application default font; 40 px right padding for the clear button | Return/Enter = Done |
| Clear button | 40 × 40 at the field's right end | 20 px disc `#404040` with a 12 × 12 "×" in `#a0a0a0` (stroke 2); pressed overlay `#60000000` on the disc | empties the field |

**Validation rules: none.** No maximum length, input mask, validator or trimming; Done is always enabled, including for an empty field. The caller receives whatever text is in the field.

### 3.8 Licence (`LicenseView`)

- Bar title: `qsTr("Lisence")` (sic). This key has no catalogue entry, so the bar shows "Lisence" in every language. The back title and the menu row use the correctly spelled, translated "License".
- Content: one vertically scrolling panel. 16 px top margin, 16 + safeBottom bottom margin. A `#303030` rectangle with 10 + safeLeft / 10 + safeRight side margins containing the licence text: `MenuPrivacyExplanation` style (13 pt `#ffffff`), 10 px padding, wrapped. Scrollbar (4.4) at the right edge, right padding 2 + safeRight, bottom padding 2 + safeBottom.
- The text is the bundled plain-text file `view/menu/license/AGOSSLicense.txt` (1,157 lines), loaded once when the menu is first built (the screen object is created eagerly and kept, unlike the other screens which are created on each visit).
- The file is headed "Third-Party Software Licenses and Copyrights Used in AG CONTROLLER" and names these components, in order: **angle, Firebase Core, freetype, glew, Mesa 3-D graphics library (with a Khronos Group notice), Little cms, libdouble-conversion, libjpeg-turbo, libpng, libtiff, libwebp, LLVM, openjpeg, pcre2, pdfium, nanopb, zlib**. It ends with "© 2021 Yamaha Corporation". A native rebuild would replace this text with the notices for its own dependencies.

### 3.9 Privacy / opt-out (`OptoutView`) — reachable on iOS only

- Bar title: "Privacy". Background `#3f3f3f`.
- Explanation box: 20 px below the bar, 20 + safeLeft / 20 + safeRight side margins, background `#303030`, text `MenuPrivacyExplanation` (13 pt `#ffffff`), 10 px padding, wrapped. Text key begins "The Software sends non-personally identifying anonymous usage data…" (full text and Japanese translation in `strings.md`; no Chinese translation exists).
- Below the box (16 px gap): label "Allow Data To Be Sent" (`MenuListItemTitle`, 17 pt white) aligned with the box's left edge, and an on/off switch aligned with the box's right edge, vertically centred on the label. Default on.
- Switch widget (`AGSwitch`, defined in the Detail part): 42 × 26; track 42 × 18.2 pill, `#77c033` when on, `#505050` when off; white 26 px round handle with a soft shadow; 200 ms `OutQuart` slide; click toggles, drag-and-release picks the nearer side.
- The switch state is persisted as `allowDataToBeSend`; every change (including the initial load when the stored value differs from the default) calls `FirebaseAnalyticsService.setEnabled(value)`.

---

## 4. Shared widgets

### 4.1 `AGText` — the app's only text element

A plain text label with these defaults: family `"Noto Sans CJK jp"` (bundled Regular and Bold OTFs), 12 pt, default colour black, elide-right when a width is imposed.

**Size rule.** Every style size goes through `calcPoint(pt) = AGScreen.optimizePointSize(pt, 72)`. The source comment: correct the point value so the rendered size is the same on every OS, as it would be at 72 dpi (the macOS convention; Windows is 96 dpi). In effect a style size of N pt means **N logical pixels of font size** (em height) everywhere; on macOS the function is presumably the identity.

**Styles.** A style is selected by assigning an `AGText.Type` enum value to `state`. A style sets colour, size and weight; where the colour cell is "—" the style leaves colour to the caller (inherited default black or an explicit value). If a caller sets a colour inline *and* uses a style that defines one, the style wins.

| # | `AGText.Type` | Colour | Size (pt) | Weight |
|---|---|---|---|---|
| 0 | `SimpleModeAreaMessage` | `#000000` | 16 | regular |
| 1 | `SimpleModeButtonTitle` | `#000000` | 13 | regular |
| 2 | `SimpleModeSoundEffectButtonTitleText` | — | 13 | regular |
| 3 | `SimpleModeSoundEffectButtonStateText` | — | 15 | bold |
| 4 | `DetailModeLayoutTitle` | `#ffffff` | 18 | bold |
| 5 | `DetailModeDetailViewTitle` | `#ffffff` | 21 | bold |
| 6 | `DetailModeOverviewMeterTitle` | `#6d7178` | 10 | regular |
| 7 | `DetailModeOverviewGraphTitle` | `#efefef` | 11 | regular |
| 8 | `DetailModeOverviewPresetTitle` | `#ffffff` | 15 | bold |
| 9 | `DetailModeDetailMeterTitle` | `#c0c0c0` | 10 | regular |
| 10 | `DetailModeDetailPresetTitle` | — | 11 | regular |
| 11 | `DetailModeDetailPresetButtonTitle` | — | 13 | regular |
| 12 | `DetailModeDetailGraphBandTitle` | — | 15 | bold |
| 13 | `DetailModeDetailTitle` | `#ffffff` | 15 | regular |
| 14 | `MenuListSectionTitle` | `#e0e0e0` | 15 | regular |
| 15 | `MenuListItemTitle` | `#ffffff` | 17 | regular |
| 16 | `MenuListDate` | `#dddddd` | 13 | regular |
| 17 | `MenuAssignableFootSwitchDisabledMessage` | `#000000` | 16 | regular |
| 18 | `MenuPrivacyExplanation` | `#ffffff` | 13 | regular |
| 19 | `MenuNavigationBarMainTitle` | `#ffffff` | 16 | bold |
| 20 | `MenuNavigationBarBackTitle` | `#aaaaaa` | 16 | regular |
| 21 | `Copyright` | `#eeeeee` | 12 | regular |
| 22 | `ButtonOnOff_Off` | `#888888` | 13 | regular |
| 23 | `ButtonOnOff_On` | `#ffffff` | 13 | regular |
| 24 | `Parameter` | `#ffffff` | 13 | regular |
| 25 | `NavigationBarTitle` | — | 23 | bold |
| 26 | `NavigationBarDemoTitle` | — | 10 | regular |
| 27 | `SimpleDetailSwitchingButtonTitle` | — | 13 | regular |
| 28 | `AlertTitle` | `#ffffff` | 16 | bold |
| 29 | `AlertMessage` | `#ffffff` | 13 | regular |
| 30 | `AlertButtonTitle` | `#ffffff` | 16 | regular |
| 31 | `AlertCheckboxTitle` | `#ffffff` | 14 | regular |
| 32 | `DeformedGAmpKnobTitle` | `#ffffff` | caller sets (default 12) | bold |
| 33 | `EULATitle` | `#000000` | 14 | bold |
| 34 | `EULAMessage` | `#000000` | 13 | regular |
| 35 | `EULANextButtonTitle` | `#ffffff` | 15 | regular |
| 36 | `SoundTestExplain` | `#ffffff` | 14 | regular |
| 37 | `SoundTestNextButtonTitle` | `#ffffff` | 22 | bold |
| 38 | `SoundTestRecordingExplain` | `#ffffff` | 18 | bold |
| 39 | `SoundTestInputMeterTitle` | `#ffffff` | 13 | regular |
| 40 | `EditMark` | — | caller sets | bold |
| 41 | `AGSliderBalloonTitle` | `#000000` | 18 | bold |

**Parameter binding.** Optional `paramID` (default `YQParamID.PARAM_DUMMY` = unbound). When bound, the label's text is the parameter's display string, `param.value(YQParameterAccessor.STRING)`, refreshed when `paramID` changes, when the parameter emits `valueChanged`, and when `updateUI()` is called (the bulk refresh after a preset/console-file load).

API: all `Text` properties, plus `paramID`, `updateUI()`, `valueUpdate()`, `calcPoint(pt)`.

### 4.2 `AGAlert` — modal dialog

One reusable dialog; each owner declares an instance and calls `open(...)`.

```
open(title, message,
     rejectTitle    = tr("OK"),     // "" hides the button
     acceptTitle    = "",           // "" hides the button
     rejectedAction = undefined,    // callback or undefined
     acceptedAction = undefined,    // callback or undefined
     checkboxTitle  = undefined)    // string shows a checkbox with that label
```

Also exposed: `checked` (read-only checkbox state), `buttonTitleOK = tr("OK")`, `buttonTitleCancel = tr("Cancel")` (context `AGAlert`).

Layout (top to bottom, width fixed at 260, height = sum of the parts, centred in the window):

| Part | Spec |
|---|---|
| Panel | `#3f3f3f`, radius 8, drop shadow offset (0, 5), blur radius 8, `#80000000`. |
| Scrim | Whole window covered with `#80000000` while open. |
| Title | `AlertTitle` (16 pt bold white), centred, word-wrapped; padding top 20, left/right 16, bottom 10. |
| Message | `AlertMessage` (13 pt white), centred, word-wrapped; padding left/right 16, bottom 12. An empty message still occupies its padding (and, in Qt, one line of height). |
| Checkbox | `AGCheckBox` (4.5) with `AlertCheckboxTitle` text (14 pt white), 8 px from the left; zero height when not requested. A fixed 10 px gap follows whether or not the checkbox is shown. |
| Button row | Height 40, margins 8 on all four sides, 8 px between buttons. Visible buttons share the width equally (118 each when both are shown, 244 when one). Each: `#606060`, radius 4, centred `AlertButtonTitle` label (16 pt white), pressed overlay `#30000000`. |

Button logic:

- The **reject** button (first title) is on the **left** and the **accept** button on the **right** on macOS and iOS. On Windows the two are swapped (accept left, reject right).
- A button whose title is the empty string is hidden. With the defaults the dialog has a single "OK" button, which is the *reject* button.
- Pressing a button starts closing the dialog and then calls the matching callback, if any.
- The dialog cannot be dismissed any other way: clicking the scrim does nothing, Esc does nothing, and key presses on the buttons are swallowed (no Return/Space activation).
- The checkbox is cleared when the dialog has finished closing, so each `open` starts unchecked. Callbacks run before that and can still read `checked`.

Animation: open = opacity 0 → 1 in 200 ms plus scale 0.5 → 1.0 in 300 ms with `OutBack` easing (slight overshoot); close = opacity 1 → 0 and scale 1.0 → 0.8, both 150 ms linear.

Uses in the shell: quit confirmation (1.3), hash mismatch (2.5), leave-Detail confirmation (3.2), console-file load confirmation and 9-file limit (3.6).

### 4.3 `AGLevelMeter` — level bar with peak lamp

API: `meterDataID` (which backend meter to read), `orientation` (`AGLevelMeter.Orientation.Portrait` = 0, default; `Landscape` = 1), `backgroundColor` (default `#000000`), `updateMeter()`; constants `defaultWidth = 8`, `defaultLength = 70`.

Geometry:

- Portrait: implicit size 8 × 70. From the top: peak lamp, full width × 4 high; 3 px gap; level bar filling the rest.
- Landscape: implicit size 70 × 8. From the left: level bar filling the width; 3 px gap; peak lamp 4 wide × full height at the right end.

Drawing (repeated on every update):

```
v   = meter.value()          // raw integer from the backend
min = meter.minimum()
max = meter.maximuim()       // sic: the backend method is spelled "maximuim"

peak lamp:  fill #d05848 if v >= max - 3, else backgroundColor
            (source comment on the "- 3": "needs checking")

level bar:  1. fill the whole bar with a 4-stop linear gradient
            2. frac = (v <= min) ? 0 : (v - min) / (max - min)
            3. cover the unlit part with backgroundColor:
                 portrait : the top    (1 - frac) of the height
                 landscape: everything right of x = frac * width
```

Gradient stops (position 0 is the "loud" end: top in portrait, right in landscape):

| Position | Colour (R, G, B) | Approx. hex |
|---|---|---|
| 0.0 | 208, 88, 72 | `#d05848` |
| 0.1 | 239, 235, 94 | `#efeb5e` |
| 0.5 | 156, 213, 70 | `#9cd546` |
| 1.0 | 113, 191, 57 | `#71bf39` |

(The source divides each channel by 256 rather than 255, so the rendered colours are about 0.4 % darker than these.) The gradient's axis runs corner to corner of the bar (portrait: top-left → bottom-right; landscape: bottom-right → top-left); on an 8 px-wide bar this is indistinguishable from a straight vertical/horizontal gradient.

Ballistics: **none in the widget.** The mapping from raw value to bar length is linear, there is no smoothing, decay or peak hold, and the peak lamp is lit only while the current value is within 3 units of the maximum. `updateMeter()` is driven by the 50 ms timer in `LayoutView` (20 frames per second) and redraws only when the raw value differs from the previously drawn one. Any attack/release behaviour seen on screen comes from the values the device or backend supplies. The unit and range of the raw value are not visible in the QML.

### 4.4 `AGScrollBar`

A scrollbar attached to a scrollable view (which must be passed in as `flickable`). It is shown only when the content is larger than the viewport in the bar's direction and is then always visible (no auto-hide). Thumb: 4 px thick, fully rounded ends, `#a0a0a0`, length proportional to viewport ÷ content. No track is drawn. Callers add padding (usually 4 px from the right edge).

### 4.5 `AGCheckBox`

API: `text`, `textType` (an `AGText.Type`), `checked`, `checkMarkColor` (default `#40c040`), `indicatorBackgroundColor` (default white).

- Box: 26 × 26, radius 3, white fill, 1 px `#202020` border, vertically centred at the left.
- Tick: `CheckMark` (4.6) in `#40c040`, stroke 2, drawn in the box inset by 2 px left/right and 4 px top/bottom (a 22 × 18 area); shown only when checked.
- Pressed overlay on the box: `#30000000`.
- Label: `AGText` in the given style, vertically centred, to the right of the box (box width plus the control's default spacing).
- Clicking anywhere on the control toggles it.

### 4.6 Small vector primitives

All are drawn inside their own bounds `w × h`; `lw` is the stroke width.

| Widget | Properties (defaults) | Shape |
|---|---|---|
| `CheckMark` | `color` (`#000000`), `lineWidth` (2) | Open polyline: (lw, lw + 0.6·(h − 2lw)) → (lw + 0.4·(w − 2lw), h − lw) → (w − lw, lw). Butt caps. |
| `Cross` | `color` (`#000000`), `lineWidth` (2), `type`: `typePlus` = 0 or `typeMulti` = 1 (default) | Round caps. `typeMulti` "×": (lw, lw)–(w − lw, h − lw) and (w − lw, lw)–(lw, h − lw). `typePlus` "+": (w/2, lw)–(w/2, h − lw) and (lw, h/2)–(w − lw, h/2). |
| `VArrow` | `color` (`#000000`), `lineWidth` (2), `direction`: `VArrow.Direction.Top` 0 (default), `Left` 1, `Bottom` 2, `Right` 3 | Stroked chevron, the apex at the middle of the named side. Left: (w − lw, lw) → (lw, h/2) → (w − lw, h − lw). Right: (lw, lw) → (w − lw, h/2) → (lw, h − lw). Top: (lw, h − lw) → (w/2, lw) → (w − lw, h − lw). Bottom: (lw, lw) → (w/2, h − lw) → (w − lw, lw). |
| `Triangle` | `color` (`#000000`), `vertexPosition`: `Triangle.VertexPosition.Top` 0 (default), `Left` 1, `Bottom` 2, `Right` 3 | Filled triangle, apex at the middle of the named side, base on the opposite side, touching the bounds. Right: (0, 0), (w, h/2), (0, h). |
| `RoundedRectangle` | `color` (`#ffffff`), `radius` (0), `topLeftRound`, `topRightRound`, `bottomRightRound`, `bottomLeftRound` (all false) | Filled rectangle whose corners are individually rounded with `radius` when their flag is set and square otherwise. |
| `EditMark` | none | White circle outline, 1 px stroke, radius (w − 2)/2, centred, with a bold white "E" centred inside at font size 0.6 × h. Used by the Detail views as the "edited" indicator. |

All of them redraw when a property changes.

### 4.7 `AGWaverA`, `AGWaverB` — unused

Neither file is instantiated anywhere in the QML. For completeness:

- `AGWaverA`: white background plus a filled area whose top edge is `y = 85 + 80·cos((x + degree)·π/180)` for x = 0…374 and whose bottom is y = 170; fill is a horizontal gradient rgb(236, 241, 243) → rgb(216, 222, 229). `updateRipple()` adds 1 to `degree` and repaints.
- `AGWaverB`: two filled circles, centre (100, 100) radius 70 and centre (200, 100) radius 50, same gradient; logs its width and height at creation.

They can be omitted from a rebuild.

### 4.8 `ModelNameDropdownList`, `EULAView`

Specified in 2.6 and 2.3.

### 4.9 `SettingListLayout` — titled single-choice list

API: `titleText`, `listModel` (rows with a `name`), `currentIndex`, `itemLeftPadding`, `itemRightPadding` (default 0), standard `enabled`.

- Title: `MenuListSectionTitle` (15 pt `#e0e0e0`), 32 px high, vertically centred, left margin `itemLeftPadding`.
- Rows directly below, full width, 60 high, 1 px apart, background `#1f1f1f`, not scrollable (the list is as tall as its rows). Label `MenuListItemTitle` (17 pt white), vertically centred, left margin `itemLeftPadding`. Pressed overlay `#30000000`.
- The selected row shows a white `CheckMark` 22 × 18 (stroke 2), vertically centred, its right edge `itemRightPadding` from the row's right edge; hidden when the control is disabled.
- Clicking a row sets `currentIndex`; the owner reacts to the change.
- Disabled: title and rows at 50 % opacity, no interaction.
- Total height = 32 + rows.

### 4.10 `AGNavigationControllerView`, `AGNavigationItem`, `MenuView`, `FileNameEditView`

Specified in 3.3 and 3.7.

---

## 5. Animations and timing

| Where | Property | Duration | Easing | Notes |
|---|---|---|---|---|
| Simple ↔ Detail | opacity of both content views | 200 ms | linear | Cross-fade; disabled until settings load. |
| Navigation bar state change | strip and bar background colour | 100 ms | linear | Icon/text colours switch instantly; disabled until settings load. |
| Menu open / close | menu opacity 0 ↔ 1 | 200 ms | linear | Hidden entirely at opacity 0. |
| Menu push / pop | horizontal slide | 400 ms (Qt default style) | `OutCubic` | Not in the app's QML; see 3.3. |
| Alert open | opacity 0 → 1; scale 0.5 → 1.0 | 200 ms; 300 ms | linear; `OutBack` | |
| Alert close | opacity 1 → 0; scale 1.0 → 0.8 | 150 ms; 150 ms | linear | |
| Model drop-down open / close | opacity | 200 ms | linear | |
| Name editor popup open / close | opacity | 200 ms | linear | |
| Console-file list: add / remove / displaced | opacity 0 → 1 / 1 → 0 / position | 200 ms each | linear | |
| Console-file edit mode | delete button and name left margins | 200 ms | `OutQuad` | |
| EULA dismissal (iOS) | opacity 1 → 0 | 500 ms | linear | |
| Opt-out switch | handle position, track colour | 200 ms | `OutQuart` | |
| Meter refresh | — | every 50 ms | — | Always running. |
| Press feedback | overlay or opacity change | instant | — | No animation on press/release. |

### `Timeout.js`

One function, imported by two Detail-mode files (`DetailMainView.qml`, `ReverbMainView.qml`) as `Tool`:

```
setTimeout(func, delayTime):
    create a one-shot timer owned by the importing component's parent
    when it fires:  popup.open()      // <- NOT func()
                    destroy the timer
    timer.interval = delayTime (ms); start
```

Semantics that matter for a rebuild:

- The `func` argument is **ignored**. The body is hard-wired to open whatever object has the id `popup` in the QML file that imported the script (in both callers that is the preset-list popup).
- Both callers pass a function that would also have opened `popup`; `DetailMainView` additionally wraps it in `if (root.visible)`, and that guard never runs. So the real behaviour is "open the preset list after `delayTime` ms, unconditionally".
- `delayTime` defaults to 0 at both call sites (`openPresetListView(delayTime = 0)`), which means "on the next event-loop turn".
- A new timer is created per call and there is no cancellation.

---

## 6. Analytics events (to be dropped in the rebuild)

All calls go to `FirebaseAnalyticsService`. No other QML file in the whole app calls it.

| Call | Arguments | When |
|---|---|---|
| `initialize()` | — | At window creation if `firstLunchFinished` is true; and when NEXT is pressed on the EULA screen. On desktop `firstLunchFinished` is never set by the QML, so the QML never calls this there. |
| `sendDeviceConnectedEvent(model, firmware)` | `ConnectionWatcher.deviceModelName`, `ConnectionWatcher.firmwareVersion` | Each time `online` changes to true; once at start-up if already online; on EULA NEXT if online. |
| `sendScreenViewEvent(isSimple, isPortrait)` | `!detailMode`, `AGScreen.orientation === AGScreen.Portrait` | When `AGScreen.ready` changes (any change); when orientation changes while ready; when the mode changes while ready; on EULA NEXT. |
| `setEnabled(flag)` | the opt-out switch state | When `allowDataToBeSend` changes (Privacy screen, iOS only). |

---

## 7. Appendix — backend interface used by this section

Non-Qt names referenced by the in-scope QML. The QML imports `com.yamaha.ag2nd 1.0` and `com.yamaha.yqframework 1.0`. Module attribution below is inferred from files that import only one of the two (for example `AGLevelMeter.qml` imports only `yqframework` and uses `YQMeterDataAccessor`; `ConsoleFileView.qml`, `RootView.qml` and `ModelNameDropdownList.qml` import only `ag2nd`); "?" means both modules were imported wherever the name is used. The QML cannot distinguish a module singleton from a global context property, so any of the "singletons" below may be registered either way.

### 7.1 Context property

| Name | Type | Used | Inference |
|---|---|---|---|
| `QML_DEBUG` | bool | `main.qml` (window size, min/max, flags). Outside scope: `view/simple/AGSoundTestButton.qml`. | Compile-time debug flag exposed to QML. False in the shipped app. |

### 7.2 Singletons

**`AGScreen`** (ag2nd)

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `window` | writable property | `AGScreen.window = rootWindow` once at start-up | Gives the backend the `QQuickWindow` to derive screen metrics, orientation and safe areas. |
| `ready` | bool property, signal `readyChanged` | Read as a guard before analytics screen events; `onReadyChanged` triggers the Simple preset recall | Becomes true when the backend has finished initialising screen/parameter state. Exact condition unknown. |
| `orientation` | enum property, signal `orientationChanged` | Compared with `AGScreen.Portrait`, `AGScreen.Landscape` | Current layout orientation. |
| `Portrait`, `Landscape` | enum values | | |
| `safeAreaTopMargin`, `safeAreaLeftMargin`, `safeAreaRightMargin`, `safeAreaBottomMargin` | real properties (bindable) | Added to margins throughout | Notch/home-indicator insets on iOS; presumably 0 on desktop. |
| `optimizePointSize(pointSize, baseDpi)` | method → real | `AGText.calcPoint`: `baseDpi` is always `72` | Converts a nominal point size so text renders at the 72-dpi-equivalent size on the current platform. |

**`ConnectionWatcher`** (ag2nd)

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `online` | bool, signal `onlineChanged` | Quit confirmation, DEMO badge, title enablement, forcing CompEQ on, analytics | True while a supported device is connected and synchronised. |
| `deviceModelName` | string | Analytics argument | Full model name of the connected device. |
| `firmwareVersion` | string (bindable) | Analytics argument; menu "Firmware: …" row | Device firmware version string. Value when offline unknown. |
| `connectedAG01` | bool, signal `connectedAG01Changed` | Title index 0; hides foot-switch section; user-guide URL | Connected (or simulated?) model is AG01. |
| `connectedAG03` | bool, signal `connectedAG03Changed` | Title index 1 | Model is an AG03 (either generation, presumably). |
| `connectedAG06` | bool, signal `connectedAG06Changed` | Title index 2 | Model is an AG06 (either generation, presumably). |
| `connectedAG1st` | bool, signal `connectedAG1stChanged` | Removes the User Guide row; disables the foot-switch section | Connected device is a first-generation AG03/AG06. |
| `setDemoModelName(modelName)` | method | Called with `AGProductInfo.AG01.modelName`, `.AG03.modelName` or `.AG06.modelName` when the title selection changes while offline | Selects which model the offline demo simulates; expected to update the `connectedAGxx` flags and parameter set. |

**`AGProductInfo`** (ag2nd)

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `AG01`, `AG03`, `AG06` | object properties, each with `.modelName` (string) | Building the drop-down; argument to `setDemoModelName` | Per-product descriptors. |
| `convertToShortModelName(modelName)` | method → string | Applied to the three `modelName`s and to the `hashMismatched` argument | Maps a full model name to the short label shown in the UI (presumably "AG01", "AG03", "AG06"). |

**`YQLanguageSelector`** (?; `YQ` prefix suggests yqframework)

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `currentLanguage` | string read/write, signal `currentLanguageChanged` | Written with `"en_US"`, `"ja_JP"`, `"zh_CN"` (Settings screen) or the stored `currentLanguage` setting; read to pick the selected row; change signal refreshes menu bar titles and updates the stored setting | Installs the matching `lang_<code>.qm` translator and retranslates the UI live. Its default before any choice is made is not in the QML. |

**`FirebaseAnalyticsService`** (?)

`initialize()`, `sendDeviceConnectedEvent(modelName, firmwareVersion)`, `sendScreenViewEvent(isSimpleMode: bool, isPortrait: bool)`, `setEnabled(bool)` — see section 6.

### 7.3 Instantiable types

**`YQDeviceList`** (?) — one instance in `main.qml`, no properties set.

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `hashMismatched(modelName)` | signal | Handler shows the mismatch alert | A device was found whose configuration hash differs from the app's. |
| `requestConnection()` | method, no arguments | Called when the user presses OK on that alert | Continue connecting; the app's configuration overwrites the device's. |

**`YQSystemEvent`** (?) — one instance in `LayoutView`.

| Member | Kind | Inference |
|---|---|---|
| `presetRecalled` | signal, no arguments used | A preset recall finished; parameters changed in bulk without individual change signals. |
| `consoleFileLoaded` | signal, no arguments used | A console file finished loading; same bulk-change situation. |

**`YQParameterAccessor`** (yqframework) — per-parameter handle.

| Member | Kind | Used with | Inference |
|---|---|---|---|
| `paramID` | property | `YQParamID.PARAM_CH1_CompEqOn` (`LayoutView`), `YQParamID.PARAM_FootSwitchFunction` (`SettingView`), caller-supplied in `AGText` | Selects the parameter. |
| `value()` | method | Foot-switch selection (result used as a list index, 0 or 1) | Current value in its native type. |
| `value(YQParameterAccessor.STRING)` | method | `AGText` | Display string. |
| `value(YQParameterAccessor.BOOL)` | method | `AGSwitch` (Detail widget reused by the opt-out screen) | Boolean view. |
| `setValue(v)` | method | `true` for CompEQ on; `0`/`1` for the foot switch | Writes the parameter (and sends it to the device). |
| `valueChanged` | signal | Refreshes the bound widget | Emitted on individual changes, but not after bulk loads. |
| `STRING`, `BOOL` | enum values | | Value-format selectors. |

**`YQParamID`** (yqframework) — enum holder. Values touched here: `PARAM_DUMMY` (the "no parameter" default), `PARAM_CH1_CompEqOn`, `PARAM_FootSwitchFunction`.

**`YQMeterDataAccessor`** (yqframework) — per-meter handle used by `AGLevelMeter`.

| Member | Kind | Inference |
|---|---|---|
| `meterDataID` | property | Selects the meter (callers pass ids defined in the Detail part). |
| `value()` | method → int | Latest raw meter reading. |
| `minimum()` | method → int | Lowest raw value. |
| `maximuim()` | method → int (name spelled exactly like this) | Highest raw value. |

**`ConsoleFileListModel`** (ag2nd) — list model, one instance per visit to the console-file screen.

| Member | Kind | Used with | Inference |
|---|---|---|---|
| role `labelName` | string | Row title; pre-fills the rename field | User-visible file name. |
| role `dateTime` | string | Row's right-hand text | Pre-formatted timestamp. |
| row count | via the list view's `count` | Compared with 9; controls the Edit button | |
| `save(name)` | method | `name` = text typed in the Add editor (unvalidated, may be empty) | Snapshot the current mixer state as a new console file. |
| `load(index)` | method | Row index | Apply the stored state; expected to end with `YQSystemEvent.consoleFileLoaded`. |
| `rename(newName, index)` | method | New text first, then row index | Rename the file. |
| `remove(index)` | method | Row index | Delete the file. |

### 7.4 Interfaces the shell expects from the hosted views

| Object | Member | Called from |
|---|---|---|
| `SimpleModeView` | `updateMeter()`, `updateUI()`, `recallPreset()`, signal `parameterChanged` | `LayoutView` |
| `DetailOverview` | `updateMeter()`, `updateUI()` | `LayoutView` |
| `AGSwitch` (`view/detail/`) | property `on` | `OptoutView` |

### 7.5 Names seen while skimming that belong to other parts

`PermissionAccessor` (instantiated only in `view/simple/soundtest/SoundTestMain.qml`), `SimpleModePresetData`, `DetailModePresetData`, the `image://cacheprovider/…` image provider, `YQMeterDataID`. Not used by any in-scope file.

### 7.6 Qt platform services used

`Qt.platform.os` (`"ios"`, `"osx"`, `"windows"`), `Qt.application.version` (shown in the menu), `Qt.application.screens` and each screen's `name`, `virtualX`, `virtualY`, `width`, `height`, `Qt.locale().name`, `Qt.openUrlExternally(url)`, `Qt.quit()`, and an `XMLHttpRequest` GET of `qrc:/view/menu/license/AGOSSLicense.txt`.

---

## 8. Reconciliation with the backend parts

Added after the binary-side parts were finished. Each line says what the backend analysis established for something this document could only infer.

### 8.1 Answers (cross-references)

| Topic | Answer | Where |
|---|---|---|
| Menu screens reachable on macOS | Menu root; **Console Files** (with the Add and Rename name editor); **Settings** (Language always; Assignable foot switch unless the current model is AG01); **License**. "User Guide" opens the browser (row absent with a first-generation device). **Privacy / opt-out is not reachable** (row deleted off iOS); the EULA screen is never shown; `SplashView` is never instantiated. | this document 3.4–3.9, verified against the QML |
| `ConsoleFileListModel` methods | `save(name)`: take the first free user-scene slot (ids `0x10001`–`0x10009`, hence the limit of 9, also enforced in the backend), set the name, write the file. `load(row)`: copy the scene's set parameters into the parameter DB, request a sync, emit `consoleFileLoaded`. `rename(name, row)`: set the name and **re-save the scene from the current mixer state** — renaming overwrites the stored parameters (keep or fix deliberately). `remove(row)`: delete the file. No name validation in the model either; an empty name is stored as given. | `presets-and-scenes.md` 4.5, 4.11 |
| Console-file storage, date | Files `scene_user_01.csv` … `scene_user_09.csv` in `~/Library/Application Support/Yamaha/AGController`; list order = slot id; `dateTime` = file creation time formatted `yyyy/MM/dd hh:mm`. | `presets-and-scenes.md` 4.1, 4.5, 4.11 |
| Hash mismatch | The hash is a 32-byte checksum over parameter ids 1–74 of the app's parameter DB, compared with the device's at every connect attempt. Match → connect silently, nothing is sent. Mismatch → the attempt is abandoned (reason 7), `hashMismatched` is emitted, and the attempt repeats about every 3 s until resolved. `requestConnection()` = forced connect: send every parameter to the device, then rewrite its hash; it blocks the GUI thread for up to 2 s. There is no path that reads the device's parameters into the app. | `session-and-sync.md` 2.3, 3.5; `app-services.md` 1.4 |
| Model names | `AGProductInfo.AG01/AG03/AG06.modelName` = "Yamaha AG01", "AG03", "AG06" (the latter two are the first-generation names; MK2 units are `AG03mk2`/`AG06mk2` = "Yamaha AG03MK2"/"Yamaha AG06MK2"). `convertToShortModelName` strips "Yamaha" and "MK2" and trims, so the drop-down reads "AG01", "AG03", "AG06". | `app-services.md` 1.6 |
| Demo model and flags | The virtual device starts as "Yamaha AG06MK2". `connectedAG01/03/06` describe the current device, real if present, otherwise the demo device, so they are valid offline. `connectedAG1st` requires a real device and is always false in demo mode. Note the drop-down passes the first-generation names "AG03"/"AG06" for indices 1 and 2. | `app-services.md` 1.5 |
| `online`, `deviceModelName`, `firmwareVersion` | `online` = a real device is in the device list; the two strings are `"---"` when offline. | `app-services.md` 1.5 |
| Orientation and safe areas | Portrait when window width < height, else Landscape; re-evaluated on width changes only. Safe-area margins come from the platform window and are 0 on the desktop. The enum is `Uninitialized = 0`, `Portrait = 1`, `Landscape = 2`. | `app-services.md` §2 |
| `optimizePointSize` | `max(C, pt × baseDpi / primaryScreen.logicalDotsPerInch)`; with 72 dpi logical on macOS it is the identity above the floor `C` (value of `C` not dumped). | `app-services.md` §2 |
| Language default | `YQLanguageSelector` is a context property created in `main()`; it starts as `"en_US"`, has no system-locale detection, and maps any unknown code to `"en_US"`. It loads `:/lang/lang_<code>.qm` and calls `engine.retranslate()`. | `app-services.md` §5 |
| Analytics | `FirebaseAnalyticsService` is a no-op stub on macOS with no network code; all four calls in section 6 can be dropped. | `app-services.md` §4 |
| Module attribution (section 7) | Confirmed: `yqframework` registers `YQParameterAccessor`, `YQMeterDataAccessor`, `YQParamID`, `YQDeviceList`, `YQSystemEvent`; `ag2nd` registers `ConsoleFileListModel` (type) and `AGScreen`, `AGProductInfo`, `ConnectionWatcher`, `FirebaseAnalyticsService` (singletons); `YQLanguageSelector` and `QML_DEBUG` (constant `false`) are context properties. | `app-services.md` §7 |
| Fonts | Both OTFs are registered with `QFontDatabase::addApplicationFont` in `main()`. | `app-services.md` §7 |
| Single instance | `main()` exits at once if another instance of the bundle is running. | `app-services.md` §7 |
| Meter data | Raw value 0–126, 1 dB per step, 126 = 0 dBFS. `minimum()` = 36 and `maximuim()` = 127 for level meters, so the bar spans −90 dBFS to +1 dB and the peak lamp lights at ≥ 124 (−2 dBFS). No hold or decay in the accessor. | `graphs-and-meters.md` 5.3, 5.4 |
| Preset icons | The `_navy` icons with no QML reference are returned by `DetailModePresetData.channelImageSource` / `reverbImageSource`. | `presets-and-scenes.md` 4.9 |
| `YQSystemEvent` | `consoleFileLoaded` is emitted on every scene load, `presetRecalled` on every library (preset) load. | `app-services.md` 1.7 |

## 9. Open questions

1. **`AGScreen.ready`.** `app-services.md` §2 describes it as a stored flag "set by QML", but no QML file assigns it (the only uses are the three reads in `main.qml` and the `onReadyChanged` handlers in `main.qml` and `LayoutView.qml`). If nothing in the binary sets it either, it stays false: the start-up `simple.recallPreset()` and every screen-view event never fire. Needs a check for a C++ writer.
2. **Splash.** `SplashView.qml` is not referenced by any QML and the described `main()` does not load it; treated as dead code unless the binary shows otherwise.
3. **Repeated mismatch alerts.** With the connect attempt repeating every ~3 s, `hashMismatched` may fire again while the alert is open (the QML would just re-set the same texts) or after OK is pressed. Whether the device layer de-duplicates is not stated.
4. **Demo model after a disconnect.** The QML does not call `setDemoModelName` when a real device goes away, so the title keeps the real model's index while the virtual device keeps whatever it was last set to; the two can disagree (for example title "AG03", demo device "Yamaha AG06MK2").
5. **`lastScreenName`.** Empty on the owner's Mac although the app has been used; the write at window destruction apparently never persists. Restoring to the last screen can be reimplemented or dropped.
6. **Preferences domain.** The owner's file is `com.com-yamaha-music.AGController`; `app-services.md` §7 did not inspect it. The keys and types in 1.4 are from that file.
7. **Qt Quick Controls style.** Not set in `main()` as described, so the Default style is assumed; it determines the menu push/pop animation (3.3) and default control metrics.
8. **Title drop-down metrics.** Sized by font metrics (row height = 1.5 × control height); exact pixels need a measurement from the running app.
9. **Quit path.** Whether Cmd-Q and the Dock's Quit go through the window's close request and so show the confirmation.
10. **`optimizePointSize` floor.** The constant `C` (minimum point size) was not dumped.
11. **Unreferenced images.** `back_fader`, `btn_on`, `btn_off`, the `_wh` icons and the unused `_gr`/`_navy` variants have no known user; the `image://cacheprovider` mapping section of `graphs-and-meters.md` (§6) is still a placeholder.
12. **Qt list-element translation and the console-file date colour** (3.5, 3.6): both follow from Qt semantics and were not observed on the running app.

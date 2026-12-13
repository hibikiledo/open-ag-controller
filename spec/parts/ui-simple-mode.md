# AG Controller 1.0.2 — UI spec: Simple mode (incl. Sound Check)

Source: the extracted QML under `qrc/view/simple/**`, plus `qrc/main.qml`, `qrc/view/LayoutView.qml`, `qrc/view/NavigationBar.qml`, `qrc/view/AGText.qml`, `qrc/view/AGAlert.qml`, `qrc/view/Cross.qml`, `qrc/preset/ch1_easy_lib_system_00..17.csv`, `qrc/preset/ch1_detail_lib_system_*.csv`, `qrc/lang/*.qm` and the SVG names in `qrc/image/`.

Conventions used in this document:

- "Certain" statements come straight from the QML. Anything that depends on Qt runtime behaviour or on the C++ side is marked **(inferred)** and repeated in section 9.
- Sizes are in Qt logical pixels. Font sizes are "pt" passed through `AGScreen.optimizePointSize(pt, 72)`, which the source comment says normalises to 72 dpi (the macOS value), so on macOS 1 pt = 1 px **(inferred)**.
- Colours are `#rrggbb`, or `#aarrggbb` when there is alpha (Qt order: alpha first).
- Font everywhere: family `"Noto Sans CJK jp"` (bundled `font/NotoSansCJKjp-Regular.otf` and `-Bold.otf`), default 12 pt, elide right.

---

## 1. Screen structure

### 1.1 Where Simple mode sits

```
Window "AG Controller"  (macOS release build: fixed 375 x 720, not resizable)
└─ LayoutView (fills window)
   ├─ Timer 50 ms, repeating, always running → detail.updateMeter(); simple.updateMeter()
   ├─ NavigationBar            top, height 44 + AGScreen.safeAreaTopMargin   (other agent)
   ├─ SimpleModeView  "simple" below the nav bar, fills the rest
   ├─ DetailOverview  "detail" same rectangle as simple                      (other agent)
   └─ MenuView        "menu"   full window, opacity 0 by default             (other agent)
```

- `SimpleModeView` and `DetailOverview` occupy the same rectangle. Which one shows is driven by `NavigationBar.state`: `"Simple"` (when `detailMode == false`) → simple opacity 1, detail opacity 0; `"Detail"` → the reverse. Each is `visible` only while its opacity is not 0.
- The switch is a 200 ms linear opacity cross-fade on both views. The transition is disabled until the nav bar's Settings have loaded, so there is no fade at launch.
- `detailMode` is persisted by the nav bar under Settings key `modeButtonChecked` (default `false` = Simple mode).
- With the window at 375 x 720 and a 44 px nav bar (safe-area margins assumed 0 on macOS), `SimpleModeView` is 375 x 676 at y = 44.

### 1.2 SimpleModeView hierarchy

```
SimpleModeView  Rectangle, colour #ebeff2  (= rgb 235,239,242)
├─ portraitBorder   Rectangle #ffffff, same geometry as grid, drawn BEHIND the grid
├─ grid             GridLayout, fills parent minus safe-area left/right/bottom margins
│   ├─ VocalPitchArea  "vocalArea"   (BackgroundSinewave)
│   ├─ MicrophoneArea  "micArea"     (BackgroundTriangle)
│   ├─ ContentArea     "contentArea" (BackgroundMetaball)
│   └─ SoundArea       "soundArea"   (plain rectangle #ebeff2)
└─ landscapeBorder  Canvas, same geometry as grid, drawn IN FRONT, hidden in portrait
```

Z-order is declaration order (later = on top). No explicit `z` is set in this view.

### 1.3 Portrait layout (the only one reachable on macOS)

Grid: 4 rows x 1 column, row spacing 2, column spacing 2. The white `portraitBorder` behind the grid shows through the 2 px gaps, so the areas are separated by 2 px white horizontal lines.

| Row | Item | Width | Height | At 375 x 676 |
|---|---|---|---|---|
| 0 | VocalPitchArea | grid width | 0.28 x grid height | 375 x 189.28 |
| 1 | MicrophoneArea | grid width | 0.28 x grid height | 375 x 189.28 |
| 2 | ContentArea | grid width | 0.28 x grid height | 375 x 189.28 |
| 3 | SoundArea | fill | fill (the remainder) | 375 x 102.16 |

(676 − 3 x 189.28 − 3 x 2 = 102.16. Qt's layout may round positions to whole pixels.)

### 1.4 Landscape layout (`AGScreen.orientation === AGScreen.Landscape`; iOS/iPad only in practice)

- Grid becomes 2 rows x 2 columns (same 2 px spacing). Fill order is left-to-right, top-to-bottom: Vocal (top-left), Microphone (top-right), Content (bottom-left), Sound (bottom-right).
- Vocal, Microphone and Content each get preferred size `grid.width/2` x `grid.height/2`; Sound fills its cell.
- `portraitBorder` is hidden; `landscapeBorder` is shown and repainted. It draws four 2 px white (`#ffffff`) line segments forming a cross that does not touch the edges or the centre:
  - vertical line at x = width/2 from y = 14 to y = height/2 − 14, and from y = height/2 + 14 to y = height − 14;
  - horizontal line at y = height/2 from x = 14 to x = width/2 − 14, and from x = width/2 + 14 to x = width − 14.
- In landscape the 2 px grid gaps show the root colour `#ebeff2` (no white rectangle behind).
- Inside SoundArea the two buttons stack vertically (see 2.5).

### 1.5 Shared text styles used in this section (`AGText.Type`)

| Style | Colour | Size | Weight |
|---|---|---|---|
| `SimpleModeAreaMessage` | `#000000` | 16 pt | regular |
| `SimpleModeButtonTitle` | `#000000` | 13 pt | regular |
| `SimpleModeSoundEffectButtonTitleText` | set by the user of the style | 13 pt | regular |
| `SimpleModeSoundEffectButtonStateText` | set by the user of the style | 15 pt | bold |
| `SoundTestExplain` | `#ffffff` | 14 pt | regular |
| `SoundTestNextButtonTitle` | `#ffffff` | 22 pt | bold |
| `SoundTestRecordingExplain` | `#ffffff` | 18 pt | bold |
| `SoundTestInputMeterTitle` | `#ffffff` | 13 pt | regular |

Note: a style is a QML state. Where a style defines a colour, it overrides a colour written on the instance. Several Sound Check labels are written with `color: "#000000"` but use a style whose colour is `#ffffff`; they render white **(inferred from QML state semantics; matches the dark popup background)**.

---

## 2. Controls

### 2.1 Vocal pitch area (`VocalPitchArea`)

Background: `BackgroundSinewave` (section 4.4), base colour `#ebeff2`. (The area's own `backgroundColor` property is declared but not connected to anything; the background always uses its built-in `#ebeff2`.)

Children, in z-order (bottom to top):

| Element | Geometry | Appearance |
|---|---|---|
| Title text | vertically centred in the space between the area top and the top of the keyboard image; horizontally centred | "What is vocal pitch?", style `SimpleModeAreaMessage` |
| Keyboard image | left = slider left + 20, right = slider right − 20 (→ 220 wide), bottom = slider top − 6 | `image/back_keyboard.svg` (viewBox 290 x 23), `sourceSize` 290 x 28, aspect-fit; tinted with a flat colour overlay `#aaaeb3` |
| Slider (`AGSlider`) | 260 wide x 62 high; horizontally centred; vertical centre = area centre + 18 | see below |
| "Low" label | top = slider bottom; horizontal centre = slider left + 37 | style `SimpleModeButtonTitle` |
| "Middle" label | top = slider bottom; horizontal centre = slider centre | same |
| "High" label | top = slider bottom; horizontal centre = slider right − 37 | same |

At 375 x 189.28: slider rect x 57.5..317.5, y 81.64..143.64; keyboard box 220 x 23 with bottom at y 75.64 (painted about 220 x 17.4, centred in that box) **(inferred from Qt image scaling)**; labels start at y 143.64 with centres at x 94.5 / 187.5 / 280.5.

#### AGSlider (three-position slider)

| Property | Value |
|---|---|
| Type | Qt Quick Controls 2 `Slider`, horizontal |
| `from` | `SimpleModePresetData.VocalPitchLow` (left end) |
| `to` | `SimpleModePresetData.VocalPitchHigh` (right end) |
| Default `value` | `SimpleModePresetData.VocalPitchMiddle` (centre) |
| `stepSize` | 1 |
| `snapMode` | snap on release (the knob follows the pointer freely while dragging, then jumps to the nearest of the three positions) |
| `live` | false — `value` changes only when the drag is released |
| Persistence | Settings key `vocalPitchSliderValue` (the numeric slider value) |

Drawing:

- Track ("back"): transparent rectangle, x = left padding, width = available width, height 31, vertically centred. With the Qt default-style padding of 6 px the track is 248 wide **(padding inferred; it is consistent with the ±37 label offsets)**.
  - A white (`#ffffff`) line 4 px high running from the centre of the left marker to the centre of the right marker.
  - Three 24 x 24 white "squircle" markers (`RectShape`, state AllWhite, curve 3; see 2.6): left one inset (62 − 24)/2 = 19 px from the track's left edge, one centred, right one inset 19 px from the right edge. Their centres are exactly the three knob-centre positions.
  - Drop shadow of the whole track: offset (0, 4), radius 8, colour `#40000000`.
- Knob: 62 x 62, x = leftPadding + visualPosition x (availableWidth − 62), vertically centred. Red-gradient squircle (`RectShape`, state RedGradietion, curve 6) with a 12 x 12 white squircle (curve 1) in its centre.
  - Drop shadow of the knob: offset (0, 4), radius 8, colour `#30ff0000` (translucent red).
- Knob centre x relative to the slider's left edge (padding 6): Low 37, Middle 130, High 223.

Interaction:

- Press (pressed becomes true): knob and knob shadow scale to 1.1 over 200 ms, easing OutBack.
- Release: scale back to 1.0 over 1000 ms, easing OutElastic. No animation on the knob's x position; the snap is instantaneous.
- When `value` changes (on release, or when Settings restores a stored value at launch), `VocalPitchArea.vocalPitchType` (an alias of `slider.value`) changes → `SimpleModeView.parameterChanged()` → preset recall (section 3.1).

### 2.2 Microphone area (`MicrophoneArea`)

Background: `BackgroundTriangle` (section 4.5), colour `#ebeff2`.

| Element | Geometry | Appearance |
|---|---|---|
| Title text | vertically centred between area top and top of the button row; horizontally centred on the row | "Which type is your microphone?" — **empty string when `ConnectionWatcher.connectedAG01` is true**; style `SimpleModeAreaMessage` |
| Button row | centred in the area both ways; spacing 16 | three `AGButton`s, each 78 x 78 |
| Label row | top = button row bottom + 4; same centre; spacing 16 | three labels, each 78 wide, centred text, style `SimpleModeButtonTitle` |

| Order | Button id | Icon | Label | Default | Visible |
|---|---|---|---|---|---|
| 1 | `dynamicButton` | `image/icon_dynamic_gr.svg` | "Dynamic" | unchecked | only when `!ConnectionWatcher.connectedAG01` |
| 2 | `condenserButton` | `image/icon_condencer_gr.svg` (sic) | "Condenser" | **checked** | always |
| 3 | `headsetButton` | `image/icon_headset_gr.svg` | "HeadSet" | unchecked | only when `!ConnectionWatcher.connectedAG01` |

- The three buttons form one exclusive group (exactly one checked).
- Hidden buttons and labels take no space, so on an AG01 the single Condenser button and its label sit centred.
- At 375 x 189.28 with three buttons: row is 266 wide (x 54.5..320.5), y 55.64..133.64; labels start at y 137.64.
- Persistence: three separate boolean Settings keys `dynamicChecked`, `condenserChecked`, `headsetChecked` (each mirrors one button's checked state).
- Derived value `microphoneType`: Dynamic button → `SimpleModePresetData.MicrophoneTypeDynamic`; Condenser → `MicrophoneTypeCondenser`; Headset → `MicrophoneTypeHeadset`; nothing checked → `MicrophoneTypeDynamic`.
- On any click on a button in the group (including a click on the already-checked one) the area emits `microphoneTypeSelected` → `SimpleModeView.parameterChanged()` → preset recall.
- When `ConnectionWatcher.connectedAG01` changes and is now true: Condenser is force-checked and `microphoneTypeSelected` is emitted (comment: "when it changes to AG01, force-select Condenser"). Nothing is restored when it later becomes false; the selection stays Condenser.

### 2.3 Content area (`ContentArea`)

Background: `BackgroundMetaball` (section 4.3), colour `#ebeff2`. Same layout pattern as the microphone area.

| Element | Text / icon |
|---|---|
| Title | "What is your content?" (`SimpleModeAreaMessage`) |
| Button 1 `speechButton` | `image/icon_speech_1_gr.svg`, label "Speech", default unchecked |
| Button 2 `singButton` | `image/icon_sing_3_gr.svg`, label "Sing", default **checked** |

- Buttons 78 x 78, spacing 16, row centred (172 wide → x 101.5..273.5 at 375 width); labels 4 px below, each 78 wide, style `SimpleModeButtonTitle`.
- Exclusive group. Persistence: boolean Settings keys `speechChecked`, `singChecked`.
- Derived `contentType`: Speech → `SimpleModePresetData.ContentTypeSpeech`; Sing → `ContentTypeSing`; nothing checked → `ContentTypeSpeech`.
- Any click in the group emits `contentTypeSelected` → `parameterChanged()` → preset recall.

### 2.4 AGButton (the square icon toggle used in 2.2 and 2.3)

| Aspect | Unchecked | Checked |
|---|---|---|
| Background | `RectShape` curve 8, state WhiteGradiation (`#ffffff` → `#f7f9fb`, white 2 px outline) | state RedGradietion (`#e7736e` → `#e56a64`, white 2 px outline) |
| Glow/shadow (drop shadow of the background, offset 0,0, radius 16, samples 16) | `#30000000` | `#80e7736e` |
| Icon (40 x 40, centred, aspect-fit, recoloured with a flat colour overlay) | `#505760` | `#ffffff` |

- The source SVG's own colour is irrelevant; only its alpha shape is used.
- Checked/unchecked colour changes animate over 200 ms (icon colour, shadow colour, and the two gradient colours of the background).
- Press: whole button scales to 1.1 in 200 ms (OutBack). Release or cancel: back to 1.0 in 1000 ms (OutElastic).
- Default size in the component is 144 x 144 but both users set 78 x 78.

### 2.5 Sound area (`SoundArea`)

Plain rectangle `#ebeff2` with a centred grid of two pill buttons:

| Orientation | Arrangement |
|---|---|
| Portrait | 1 row x 2 columns, spacing 16: [Sound Check 110 x 36] [Reverb 120 x 36] → 246 x 36 block, centred (x 64.5, y 33.08 in the 375 x 102.16 area) |
| Landscape | 2 rows x 1 column, spacing 16, each button horizontally centred |

#### 2.5.1 Sound Check button (`AGSoundTestButton`)

- Pill: rectangle `#5e656c`, radius = height/2. Drop shadow offset (0, 4), radius 8, colour `#60000000`.
- Label "Sound Check": colour `#f7f7f7`, 13 pt regular, centred, 8 px left/right margins, auto-shrinks to fit (minimum 1 pt).
- Press/release scale animation identical to AGButton (1.1 in 200 ms OutBack; 1.0 in 1000 ms OutElastic), applied to the button and its shadow.
- The button is declared checkable but its checked state is not used or shown.
- Click:
  - if the build flag `QML_DEBUG` is true → open the Sound Check popup regardless of connection (comment: "open in Demo mode too, for debugging");
  - else if `ConnectionWatcher.online` → open the popup (section 5);
  - else → alert: title "Cannot be used offline", message "connect to AG.", single OK button, no action.
- When `ConnectionWatcher.online` changes to false the popup is closed (comment: "close the SoundTest screen when going offline").

#### 2.5.2 Reverb button (`AGReverbButton`)

Bound to one device parameter: `YQParamID.PARAM_CH1_EffectSendOn`, through a `YQParameterAccessor`.

| Aspect | OFF | ON |
|---|---|---|
| Pill background (radius = height/2) | `#ffffff` | `#e7736e` |
| "Reverb" label (13 pt regular, left margin 20, vertically centred) | `#000000` | `#ffffff` |
| State label (15 pt bold, horizontal centre = right edge − 32, vertically centred) | "OFF", `#000000` | "ON", `#ffffff` |
| Drop shadow (offset 0,4, radius 8) | `#30000000` | `#80e7736e` |

- "OFF"/"ON" are literal strings, not translated.
- All four colour changes animate over 200 ms.
- Displayed state `on` = `paramEffect.value(YQParameterAccessor.BOOL)`. It is refreshed (a) at creation, (b) on the accessor's `valueChanged` signal, (c) when `updateUI()` is called (after a preset recall or console-file load; see 3.3).
- Click: `paramEffect.setValue(!on)`. The button does not flip its own display; it waits for `valueChanged`/`updateUI`.
- Not checkable, not persisted in Settings by the QML. A preset recall overwrites this parameter (presets carry `Effect1.On`; see 3.2).
- Press/release scale animation as above (button and shadow).

### 2.6 RectShape (the rounded "squircle")

Used for AGButton backgrounds, the slider knob and markers.

Path, with `w`,`h` the item size, `lw` = line width (2 in all states), `x0=y0=lw`, `x1=w−lw`, `y1=h−lw`, `c` = `curve`:

```
moveTo  (midX, y0)
cubicTo (x1−c, y0)   (x1, y0+c)   → (x1, midY)
cubicTo (x1, y1−c)   (x1−c, y1)   → (midX, y1)
cubicTo (x0+c, y1)   (x0, y1−c)   → (x0, midY)
cubicTo (x0, y0+c)   (x0+c, y0)   → (midX, y0)
```

(`midX = x0+(x1−x0)/2`, `midY` likewise.) `curve` = 0 puts both control points on the corner (closest to a square); larger values round it more.

Fill: linear gradient from (x0, y0) to (x1, y1) — top-left to bottom-right. Then a 2 px stroke in the line colour.

| State name | Gradient from | Gradient to | Line |
|---|---|---|---|
| `"AllWhite"` (default) | `#ffffff` | `#ffffff` | `#ffffff`, 2 px |
| `"WhiteGradiation"` | `#ffffff` | `#f7f9fb` | `#ffffff`, 2 px |
| `"RedGradietion"` | `#e7736e` | `#e56a64` | `#ffffff`, 2 px |

On any state change the two gradient colours animate over 200 ms; a 30 fps helper timer repaints the canvas for about 1 s (31 ticks) to show the animation.

---

## 3. Selection logic: UI state → preset

### 3.1 When a preset recall happens

`SimpleModeView.recallPreset()` is called from `LayoutView` in exactly these cases:

1. `AGScreen.ready` changes while not in Detail mode (comment: "recall the preset at app launch").
2. The nav bar's `detailMode` changes to false (Detail → Simple). The nav bar first shows a confirmation alert ("The Preset setting value changes. Are you sure?", Cancel / OK); only OK flips the mode.
3. `SimpleModeView.parameterChanged()` fires while `navigationBar.state === "Simple"`. Sources of `parameterChanged`:
   - vocal slider value changed (release after drag; also the Settings restore at launch if it differs from Middle);
   - any click on a microphone button; the forced Condenser selection when an AG01 connects;
   - any click on a content button.

Not a trigger in the QML: `ConnectionWatcher.online` becoming true. On that event `LayoutView` only forces `YQParamID.PARAM_CH1_CompEqOn` to `true` when in Simple mode (comment: "if we come online while the Simple screen is showing, force CompEQ ON"). Whether the C++ side re-sends the Simple preset on connect is an open question.

### 3.2 What a recall does

```
recallPreset():
    SimpleModePresetData.recall(vocalArea.vocalPitchType,      // slider value
                                micArea.microphoneType,        // enum
                                contentArea.contentType)       // enum
    // then keep Detail mode's CH1 preset selection in step:
    table = ConnectionWatcher.connectedAG01 ? AG01 table : AG03/06 table
    find the row whose (vocal, mic, content) equals the current selection
    if found: DetailModePresetData.channel1.currentPresetIndex = row.detailCh1PresetIndex
```

Source comment on the second half: "Also update the Detail CH1 preset name. Presets equivalent to the Simple ones exist in Detail CH1, but internally they are different things, so convert."

The mapping from the three arguments to a `ch1_easy_lib_system_NN.csv` file happens inside C++ (`SimpleModePresetData.recall`) and is not visible in QML. The table below combines (a) the QML bind tables (certain) with (b) the `;Name` field of each easy preset file, which spells out the combination (so the file column is **inferred, but unambiguous by name**).

Slider position → vocal value: left = Low, centre = Middle, right = High.

| Vocal | Mic | Content | Easy preset file (inferred by name) | Preset name in file | Detail CH1 index, AG03/AG06 (certain) | Detail CH1 index, AG01 (certain) |
|---|---|---|---|---|---|---|
| High | Dynamic | Speech | `ch1_easy_lib_system_00.csv` | Voice High/Speech/Dynamic | 0 | — |
| High | Dynamic | Sing | `…_01.csv` | Voice High/Sing/Dynamic | 1 | — |
| High | Condenser | Speech | `…_02.csv` | Voice High/Speech/Condenser | 2 | 0 |
| High | Condenser | Sing | `…_03.csv` | Voice High/Sing/Condenser | 3 | 1 |
| High | Headset | Speech | `…_04.csv` | Voice High/Speech/Headset | 4 | — |
| High | Headset | Sing | `…_05.csv` | Voice High/Sing/Headset | 5 | — |
| Middle | Dynamic | Speech | `…_06.csv` | Voice Middle/Speech/Dynamic | 6 | — |
| Middle | Dynamic | Sing | `…_07.csv` | Voice Middle/Sing/Dynamic | 7 | — |
| Middle | Condenser | Speech | `…_08.csv` | Voice Middle/Speech/Condenser | 8 | 2 |
| Middle | Condenser | Sing | `…_09.csv` | Voice Middle/Sing/Condenser | 9 | 3 |
| Middle | Headset | Speech | `…_10.csv` | Voice Middle/Speech/Headset | 10 | — |
| Middle | Headset | Sing | `…_11.csv` | Voice Middle/Sing/Headset | 11 | — |
| Low | Dynamic | Speech | `…_12.csv` | Voice Low/Speech/Dynamic | 12 | — |
| Low | Dynamic | Sing | `…_13.csv` | Voice Low/Sing/Dynamic | 13 | — |
| Low | Condenser | Speech | `…_14.csv` | Voice Low/Speech/Condenser | 14 | 4 |
| Low | Condenser | Sing | `…_15.csv` | Voice Low/Sing/Condenser | 15 | 5 |
| Low | Headset | Speech | `…_16.csv` | Voice Low/Speech/Headset | 16 | — |
| Low | Headset | Sing | `…_17.csv` | Voice Low/Sing/Headset | 17 | — |

Closed form: with v = {High 0, Middle 1, Low 2}, m = {Dynamic 0, Condenser 1, Headset 2}, c = {Speech 0, Sing 1}: index = 6v + 2m + c (AG03/AG06); index = 2v + c (AG01, Condenser only).

- "—" = no row in the AG01 table. If the selection has no row, the Detail CH1 index is left unchanged (the `recall` call is still made with whatever the selection is).
- First-run defaults: Middle / Condenser / Sing → preset 09 "Voice Middle/Sing/Condenser".
- The Detail CH1 library file `ch1_detail_lib_system_NN.csv` for NN = 00..17 has the same name as easy preset NN. The AG01 indices 0..5 match the six Condenser presets, which are also the only voice presets whose `ModelBitmap` is 31 rather than 30 — so bit 0 of `ModelBitmap` probably means "available on AG01" **(inferred)**.

### 3.3 After a recall — UI refresh

`YQSystemEvent.onPresetRecalled` (in `LayoutView`): if in Simple mode → `simple.updateUI()` → `soundArea.updateUI()` → Reverb button re-reads `PARAM_CH1_EffectSendOn`. The comment explains that parameter changes made by a preset or console-file load do not fire `YQParameterAccessor.valueChanged` (for performance), hence this explicit refresh. The Detail view is deliberately not refreshed while Simple is showing (to avoid a momentary freeze); it refreshes when the user switches to Detail.

`YQSystemEvent.onConsoleFileLoaded`: if in Simple mode, force `detailMode = true`; then `simple.updateUI()` and `detail.updateUI()`.

Consequence for the Reverb button: every recall sets reverb from the preset — OFF for all Speech presets (`Effect1.On` = 0), ON for all Sing presets (`Effect1.On` = 1). The user's manual toggle lasts until the next recall (including re-clicking the already-selected button, which re-recalls).

### 3.4 The 18 easy presets (`preset/ch1_easy_lib_system_00..17.csv`)

File format: ASCII, two lines. Line 1 is a header starting with `;Name`; line 2 is the values. 43 comma-separated columns.

**Column order is not the same in every file**: files 00, 01 and 03 have `Effect1.On,FXSend1`; the other fifteen have `FXSend1,Effect1.On`. A parser must match values to header names, not positions. The table below is by header name.

Columns 00–17 are the file numbers; the preset names are in table 3.2.

| Column (CSV header) | 00 | 01 | 02 | 03 | 04 | 05 | 06 | 07 | 08 | 09 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `Effect1.On` | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 | 0 | 1 |
| `FXSend1` | 0 | -13 | 0 | -13 | 0 | -16 | 0 | 0 | 0 | -13 | 0 | -16 | 0 | -13 | 0 | -13 | 0 | -16 |
| `Pan1` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `HPF1.On` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `HPF1.Frequency` | 75 | 75 | 60 | 60 | 85 | 85 | 75 | 75 | 60 | 60 | 100 | 100 | 75 | 75 | 60 | 60 | 85 | 85 |
| `Comp1.On` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `Comp1.Threshold` | -20 | -18 | -20 | -18 | -18 | -18 | -20 | -18 | -20 | -18 | -18 | -18 | -20 | -18 | -20 | -18 | -18 | -18 |
| `Comp1.Ratio` | 6 | 3 | 6 | 3 | 3.5 | 3 | 6 | 3 | 6 | 3 | 3.5 | 3 | 6 | 3 | 6 | 3 | 3.5 | 3 |
| `Comp1.Gain` | 4 | 2 | 4 | 2 | 5 | 2 | 4 | 2 | 4 | 2 | 5 | 2 | 4 | 2 | 4 | 2 | 5 | 2 |
| `Comp1.Attack` | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 | 30 | 35 |
| `Comp1.Release` | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 | 109 | 218 |
| `EQ1.On` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `EQ1.Low.Type` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `EQ1.Low.Freq` | 355 | 355 | 160 | 160 | 100 | 100 | 355 | 355 | 160 | 160 | 100 | 100 | 355 | 355 | 160 | 160 | 100 | 100 |
| `EQ1.Low.Gain` | -4 | -4 | 1.5 | 1.5 | -2 | -2 | -4 | -4 | 1.5 | 1.5 | -2 | -2 | -4 | -4 | 1.5 | 1.5 | -2 | -2 |
| `EQ1.Low.Q` | 2 | 2 | 0.7 | 0.7 | 8 | 8 | 2 | 2 | 0.7 | 0.7 | 8 | 8 | 2 | 2 | 0.7 | 0.7 | 8 | 8 |
| `EQ1.MidLow.Type` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `EQ1.MidLow.Freq` | 800 | 800 | 850 | 850 | 400 | 400 | 800 | 800 | 850 | 850 | 400 | 400 | 800 | 800 | 850 | 850 | 400 | 400 |
| `EQ1.MidLow.Gain` | -3 | -3 | -3 | -3 | -4 | -3 | -3 | -3 | -4 | -4 | -4 | -3 | -3 | -3 | -3 | -3 | -4 | -3 |
| `EQ1.MidLow.Q` | 1.6 | 1.6 | 2.5 | 2.5 | 2.5 | 2.5 | 1.6 | 1.6 | 2.5 | 2.5 | 2.5 | 2.5 | 1.6 | 1.6 | 2.5 | 2.5 | 2.5 | 2.5 |
| `EQ1.MidHigh.Type` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| `EQ1.MidHigh.Freq` | 2800 | 2800 | 3750 | 2360 | 670 | 670 | 2800 | 2800 | 2360 | 2360 | 670 | 670 | 2800 | 2800 | 2360 | 2360 | 670 | 670 |
| `EQ1.MidHigh.Gain` | 2 | -3 | 3 | -4.2 | -4 | -4 | 2 | 2 | -1.5 | -3 | -4 | -4 | 2 | -3 | 1.8 | -4.2 | -4 | -4 |
| `EQ1.MidHigh.Q` | 4 | 4 | 0.63 | 3.2 | 0.8 | 0.8 | 4 | 4 | 3.2 | 3.2 | 0.8 | 0.8 | 4 | 4 | 0.8 | 3.2 | 0.8 | 0.8 |
| `EQ1.High.Type` | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 | 0 | 0 |
| `EQ1.High.Freq` | 4750 | 3750 | 6700 | 3750 | 3750 | 3750 | 5600 | 5600 | 4250 | 4250 | 5300 | 5600 | 1900 | 8500 | 6700 | 5600 | 3750 | 5600 |
| `EQ1.High.Gain` | 3.4 | 3 | -4 | 2 | 2.1 | 3 | 3.4 | 3.4 | 2 | 2 | 2.1 | 3 | 3.4 | 4 | -4 | -2 | 2.1 | 2.8 |
| `EQ1.High.Q` | 0.7 | 0.63 | 5 | 0.63 | 0.8 | 0.5 | 1 | 1 | 1 | 1 | 0.5 | 0.8 | 0.7 | 0.7 | 5 | 5 | 0.8 | 0.8 |
| `Rev.RevTime` | 4 | 2 | 4 | 2 | 4 | 1.7 | 4 | 2 | 4 | 2 | 4 | 1.7 | 4 | 2 | 4 | 2 | 4 | 1.7 |
| `Rev.Diffusion` | 3 | 10 | 3 | 8 | 3 | 8 | 3 | 10 | 3 | 8 | 3 | 8 | 3 | 10 | 3 | 8 | 3 | 8 |
| `Rev.HPF CUT` | 475 | 20 | 475 | 90 | 475 | 90 | 475 | 20 | 475 | 90 | 475 | 90 | 475 | 20 | 475 | 90 | 475 | 90 |
| `Rev.LPF CUT` | 5600 | 10000 | 5600 | 8000 | 5600 | 8000 | 5600 | 10000 | 5600 | 8000 | 5600 | 8000 | 5600 | 10000 | 5600 | 8000 | 5600 | 8000 |
| `Rev.RevDelay` | 99.3 | 3.2 | 99.3 | 18.7 | 99.3 | 18.7 | 99.3 | 3.2 | 99.3 | 18.7 | 99.3 | 18.7 | 99.3 | 3.2 | 99.3 | 18.7 | 99.3 | 18.7 |
| `Rev.Density` | 1 | 4 | 1 | 3 | 1 | 3 | 1 | 4 | 1 | 3 | 1 | 3 | 1 | 4 | 1 | 3 | 1 | 3 |
| `Rev.E/R balance` | 40 | 99 | 40 | 32 | 40 | 30 | 40 | 99 | 40 | 32 | 40 | 30 | 40 | 99 | 40 | 32 | 40 | 30 |
| `Rev.InitialDelay` | 99.3 | 15.8 | 99.3 | 10.1 | 99.3 | 10.1 | 99.3 | 15.8 | 99.3 | 10.1 | 99.3 | 10.1 | 99.3 | 15.8 | 99.3 | 10.1 | 99.3 | 10.1 |
| `Rev.HighDump` | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 | 8 | 7 |
| `Rev.F/B Level` | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 | 69 | 64 |
| `Rev.Dry/Wet` | -0.1 | -0.1 | 0 | 0 | 0 | 0 | -0.1 | -0.1 | 0 | 0 | 0 | 0 | -0.1 | -0.1 | 0 | 0 | 0 | 0 |
| `CompEQ.On` | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 | 1 |
| `Category` | 1 | 1 | 2 | 2 | 3 | 3 | 1 | 1 | 2 | 2 | 3 | 3 | 1 | 1 | 2 | 2 | 3 | 3 |
| `ModelBitmap` | 30 | 30 | 31 | 31 | 30 | 30 | 30 | 30 | 31 | 31 | 30 | 30 | 30 | 30 | 31 | 31 | 30 | 30 |

Observations (data as shipped; do not "fix" without checking the device):

- Compared with the Detail CH1 library, each easy preset adds `Effect1.On`, the eleven `Rev.*` reverb parameters and `CompEQ.On` (always 1).
- Two values differ between an easy preset and the Detail preset of the same number: preset 06 `EQ1.Low.Freq` is 355 (easy) vs 375 (detail); preset 08 `FXSend1` is 0 (easy) vs −13 (detail).
- Preset 07 (Middle/Sing/Dynamic) has `FXSend1` 0 and `EQ1.MidHigh.Gain` 2 where the other Sing/Dynamic presets (01, 13) have −13 and −3.
- `Category`: 1 = Dynamic, 2 = Condenser, 3 = Headset (matches the names). `ModelBitmap`: 31 for Condenser presets, 30 for the rest.
- Units and the mapping of these columns to MIDI parameter IDs are not in the QML (binary/protocol side).

---

## 4. Animations and timing

### 4.1 Summary table

| What | Duration / rate | Easing |
|---|---|---|
| Simple ↔ Detail cross-fade | 200 ms (opacity) | linear |
| Button / knob press scale → 1.1 | 200 ms | OutBack |
| Button / knob release scale → 1.0 | 1000 ms | OutElastic |
| AGButton, Reverb colour changes | 200 ms | linear |
| RectShape gradient colour change | 200 ms; canvas repainted at 30 fps for ~1 s | linear |
| Meter poll (`LayoutView` timer) | every 50 ms, always running | — |
| Background timers (`FpsTimer`) | nominal 60 fps, but see 4.2 | — |
| Sound Check popup open | opacity 0→1 in 200 ms; scale 0.2→1.0 in 400 ms | OutBack on scale |
| Sound Check popup close | opacity 1→0 in 150 ms; scale 1.0→0.6 in 250 ms | linear |
| Alert open / close (shared `AGAlert`) | open: opacity 200 ms, scale 0.5→1 in 300 ms OutBack; close: opacity 150 ms, scale 1→0.8 in 150 ms | |
| Explanation page image/text rotation | every 3000 ms; 500 ms opacity cross-fade | linear |
| Recording progress | 20 ms tick, 250 ticks = 5000 ms | — |

### 4.2 `FpsTimer` — the backgrounds are effectively static in this build

`FpsTimer` is a repeating timer with `fps = 60` (interval 1000/60 ms), a `frame` counter (0..59, reset when running changes) and a monotonically increasing `count`. It runs while its parent canvas is visible.

However its own tick handler ends with `stop()`, under the comment "ZANTEI (provisional): draw only once". So in the shipped app each background timer fires **once** each time its canvas becomes visible, then stops. Result **(inferred from the code; verify against the running app)**:

- All three backgrounds are drawn as a still image, with `count` = 1 on first show (the jitter offsets are then about 1–5 % of their amplitude, i.e. sub-pixel to ~1 px).
- Each time Simple mode is shown again (e.g. after returning from Detail), `count` advances by 1 and the canvas repaints once.

The algorithms below describe the full animation as written, so a rebuild can either reproduce the still frame or enable the motion.

Shared colours:

| Name | Value |
|---|---|
| base / `gradientFrom` | `#ebeff2` (235,239,242) |
| `gradientTo1` | `#e1e7eb` (225,231,235) |
| `gradientTo2` | `#d6dee5` (214,222,229) |
| `gradientTo3` | `#cbd4de` (203,212,222) |

Shared jitter function (Metaball and Triangle), a sine of `freq` Hz sampled at the frame counter:

```
jitter(freq, fps, count):
    fpl = fps / freq                       // frames per cycle
    return sin( ((count mod fpl) / fpl) * 2π )
```

### 4.3 `BackgroundMetaball` (Content area)

Rectangle `#ebeff2` with an antialiased canvas. Let `w`,`h` be the area size.

```
center1 = (0.3 w, h/2)     radius1 = int(0.4 h)
center2 = (0.7 w, h/2)     radius2 = int(0.3 h)

each frame (fps = 60, count = frame counter):
    cx1 = center1.x + jitter(0.2) * 5
    cy1 = center1.y + jitter(0.1) * 5
    r1  = radius1   + jitter(0.4) * 3
    cx2 = center2.x + jitter(0.1) * 20
    cy2 = center2.y + jitter(0.2) * 10
    r2  = radius2   + jitter(0.2) * 10

    clear
    for each layer, back to front:
        layer A: metaball( (cx1+10, cy1), r1+10, (cx2+15, cy2), r2+20 )  fill gradient → gradientTo1
        layer B: metaball( (cx1+5,  cy1), r1+5,  (cx2+5,  cy2), r2+10 )  fill gradient → gradientTo2
        layer C: metaball( (cx1,    cy1), r1,    (cx2,    cy2), r2    )  fill gradient → gradientTo3
```

Every layer's fill is a horizontal linear gradient from x = 10 (`#ebeff2`) to x = w − 10 (the layer's "to" colour). All three calls use `handleSize = 2.4`, `v = 0.8`.

The two radii are stored in integer properties, so 0.4 h and 0.3 h lose their fraction. At 375 x 189.28: centres (112.5, 94.64) and (262.5, 94.64); radii 75.7 → 76 and 56.8 → 57 if Qt rounds, 75 and 56 if it truncates (not determinable from the QML; 1 px either way).

`metaball(c1, r1, c2, r2, handleSize, v)` builds one closed path (algorithm credited in the source to https://varun.ca/metaballs/; source comment warns that if circle 2 is much larger than circle 1 the connecting path self-intersects):

```
d = distance(c1, c2)
if r1 == 0 or r2 == 0: return (no path)
if d > r1 + 3*r2:            path = two separate full circles
else if d <= |r1 − r2|:      path = the larger circle only
else:
    if d < r1 + r2:          // circles overlap: angles to the intersection points (law of cosines)
        u1 = acos( (r1² + d² − r2²) / (2 r1 d) )
        u2 = acos( (r2² + d² − r1²) / (2 r2 d) )
    else: u1 = u2 = 0
    θ         = atan2(c2.y − c1.y, c2.x − c1.x)
    maxSpread = acos( (r1 − r2) / d )
    a1 = θ + u1 + (maxSpread − u1) * v
    a2 = θ − u1 − (maxSpread − u1) * v
    a3 = θ + π − u2 − (π − u2 − maxSpread) * v
    a4 = θ − π + u2 + (π − u2 − maxSpread) * v
    p1 = c1 + r1*(cos a1, sin a1)      p2 = c1 + r1*(cos a2, sin a2)
    p3 = c2 + r2*(cos a3, sin a3)      p4 = c2 + r2*(cos a4, sin a4)
    d2 = min(v * handleSize, distance(p1, p3) / (r1 + r2)) * min(1, 2d / (r1 + r2))
    h1 = p1 + r1*d2*(cos(a1 − π/2), sin(a1 − π/2))
    h2 = p2 + r1*d2*(cos(a2 + π/2), sin(a2 + π/2))
    h3 = p3 + r2*d2*(cos(a3 + π/2), sin(a3 + π/2))
    h4 = p4 + r2*d2*(cos(a4 − π/2), sin(a4 − π/2))
    path: moveTo p1
          cubicTo h1, h3 → p3
          arc centre c2 radius r2 from angle a3 to a4, anticlockwise
          cubicTo h4, h2 → p2
          arc centre c1 radius r1 from angle a2 to a1, anticlockwise
          close
```

(Angles are canvas angles: y grows downward.)

### 4.4 `BackgroundSinewave` (Vocal pitch area)

Rectangle `#ebeff2` with an antialiased canvas. Two wave generators are summed:

| Generator | width | target amplitude ("height") | phaseOffset | frequency (cycles across the width) | speed (phase px per frame) |
|---|---|---|---|---|---|
| wave 0 | canvas width | 0.22 x canvas height | 0 | 1.2 | +0.1 |
| wave 1 | canvas width | 0.14 x canvas height | 0 | 0.7 | −0.5 |

Each generator has state `phase` (starts 0) and `amplitude` (starts **1**, not the target). The generators are re-created (state reset) whenever the canvas width or height changes.

```
generate():                                  // called once per paint, per generator
    for x in 0 .. width−1:
        out[x] = sin( (x + phase + phaseOffset) / (width / π / (2*frequency)) ) * amplitude
               // = sin( 2π * frequency * (x + phase) / width ) * amplitude
        amplitude = 0.0005 * targetAmplitude + 0.9995 * amplitude     // eased per sample
    return out

per timer tick:   phase += speed for both generators; request repaint

paint:
    clear
    fill style = horizontal linear gradient, x = 0 (#ebeff2) → x = width (gradientTo2 #d6dee5)
    path: start at (0, h/2 + w0[0] + w1[0]); line to (x, h/2 + w0[x] + w1[x]) for x = 1 .. width−1;
          line to (width, h); line to (0, h); close; fill
```

So the picture is the region below a wavy line through the vertical middle, shaded darker to the right.

Because amplitude is eased per sample and persists between paints, the wave height grows with the number of paints: after k paints of width W, amplitude = T − (T − 1) x 0.9995^(W·k) (T = target). Within one paint the amplitude also rises from left to right. With W = 375, h = 189.28: wave 0 goes 1 → ~8.0 px during the first paint, ~13.7 px after the second (T = 41.6); wave 1 goes 1 → ~5.4 px (T = 26.5). With the timer stopped after one tick (4.2) the shipped app therefore shows a low-amplitude still wave whose height depends on how many times the canvas has been painted **(inferred; compare with a screenshot)**. If the timer ran continuously the amplitude would reach ~99 % of target in about 25 frames and the two waves would scroll at 6 px/s (left) and 30 px/s (right).

### 4.5 `BackgroundTriangle` (Microphone area)

Rectangle `#ebeff2` with an antialiased canvas. Two triangles, vertices as fractions of (w, h):

| Triangle | Vertex 0 | Vertex 1 | Vertex 2 |
|---|---|---|---|
| 1 | (0.08, 0.24) | (0.83, 0.11) | (0.24, 0.60) |
| 2 | (0.83, 0.14) | (0.96, 0.82) | (0.66, 0.90) |

```
jitterfreq = [0.2, 0.1, 0.4, 0.1, 0.2, 0.5]      // (x,y) pairs for vertex 0, 1, 2 — same for both triangles
for each triangle, for i in 0..2:
    x = vertex[i].x + jitter(jitterfreq[2i])   * 5
    y = vertex[i].y + jitter(jitterfreq[2i+1]) * 5
    i == 0 ? moveTo(x, y) : lineTo(x, y)
```

Both triangles go into one path, filled once with a horizontal linear gradient x = 0 (`#ebeff2`) → x = w (`#d6dee5`). Amplitude is 5 px for every coordinate.

---

## 5. Sound Check ("Sound Test")

### 5.1 Popup container

- Opened by the Sound Check button (2.5.1). Modal popup parented to the window overlay; dim layer `#80000000`; closes on Escape only (a click outside does not close it); content clipped.
- Size: 0.9 x overlay width − left/right safe-area margins by 0.9 x overlay height − top/bottom safe-area margins, centred. At 375 x 720: 337.5 x 648 at (18.75, 36).
- Content `SoundTestMain`: rectangle `#5e656c`, corner radius 20, containing a page stack.
- Close button, always on top (`z: 1`) on every page: 40 x 40 hit area at top-right (4 px margins); draws an 18 x 18 white "x" (2 px round-capped lines) placed 14 px from the hit area's top and right; opacity 0.3 while pressed. Click → popup closes.
- Navigation is forward-only: pages are pushed on a stack and there is no back control. Page-change animation is whatever the Qt Quick Controls style's default `StackView` push transition is (not specified in the QML).

### 5.2 Lifecycle

Each time the content becomes visible or hidden:

```
on visible changed:
    stack.clear(); stack.push(introPage)             // always restart at the intro
    if visible:
        if ConnectionWatcher.connectedAG01: audioInput = new AudioInput
        audioRecorder = new AudioRecorder
        audioPlayer   = new AudioPlayer
    else:
        destroy audioInput (if any), audioRecorder, audioPlayer
```

`PermissionAccessor` is a permanent child of `SoundTestMain`.

While the popup content is visible, the 50 ms `LayoutView` timer calls `updateMeter()` on the current page if the page has that function (only explanation pages do).

"MK2" test used for image choice: `connectedMK2()` = true when `!ConnectionWatcher.online` (comment: debug convenience, since the screen is normally unreachable offline), otherwise `!ConnectionWatcher.connectedAG1st`.

### 5.3 Intro page

- Text (style `SoundTestExplain`, wrapped, 20 px left/right margins, vertically centred then shifted up by 0.2 x its own height): "By recording and playing back your own voice, you can check and adjust the volume of your own voice being delivered."
- NEXT button: bottom margin 20, left/right margins 12, height 40, no background, label "NEXT" (style `SoundTestNextButtonTitle`, centred), opacity 0.3 while pressed.
- NEXT click:

```
allowed = permissionAccessor.requestAudioAccess()        // synchronous bool
if allowed:
    if ConnectionWatcher.connectedAG01:
        audioInput.openAG()                              // see note
        push page01_1
    else if ConnectionWatcher.connectedAG03: push page03_1
    else if ConnectionWatcher.connectedAG06: push page06_1
    else: assertion failure (nothing pushed)
else:
    alert( title   "Access to the microphone is not allowed",
           message "Please allow access to the microphone from the settings screen.",
           one button "OK" → permissionAccessor.openAppSettings() )
```

Note (translated comment): "For AG01 the metering point of the meter to display is special and can only be obtained over USB. So start a connection with the AG as the audio input source."

### 5.4 Page sequences

`E` = ExplanationPage, `R` = RecordingPage. Image IDs are `image://cacheprovider/<ID>`.

**AG01** (`connectedAG01`)

| # | Type | Text key(s) | Image ID(s) | Meter | Play | Help | Next label → action |
|---|---|---|---|---|---|---|---|
| 01_1 | E | `ag01_1` | `AG01_1` | shown, `YQMeterID.METER_CH1_Output_AG01` | – | – | NEXT → 01_2 |
| 01_2 | E | `ag01_2` | `AG01_2` | shown, `METER_CH1_Output_AG01` | – | – | NEXT → 01_3 |
| 01_3 | R | (5.6) | – | – | – | – | NEXT → 01_4 |
| 01_4 | E | `ag01_3a`, `ag01_3b` | `AG01_3`, `AG01_4` | hidden (ID set to `METER_CH1_Output_AG01`) | yes | yes | CLOSE → close popup |

**AG03** (`connectedAG03`)

| # | Type | Text key(s) | Image ID(s) if MK2 | Image ID(s) if not MK2 | Meter | Play | Help | Next |
|---|---|---|---|---|---|---|---|---|
| 03_1 | E | `ag03_1` | `AG03MK2_1` | `AG03_1` | shown, default `YQMeterID.METER_CH1_Input` | – | – | NEXT → 03_2 |
| 03_2 | E | `ag03_2` | `AG03MK2_2` | `AG03_2` | shown | – | – | NEXT → 03_3 |
| 03_3 | E | `ag03_3` | `AG03MK2_3` | **`AG03_2`** (sic — not `AG03_3`) | shown | – | – | NEXT → 03_4 |
| 03_4 | R | (5.6) | – | – | – | – | – | NEXT → 03_5 |
| 03_5 | E | `ag03_4a`, `ag03_4b` | `AG03MK2_4`, `AG03MK2_5` | `AG03_4`, `AG03_5` | hidden | yes | yes | CLOSE → close popup |

**AG06** (`connectedAG06`)

| # | Type | Text key(s) | Image ID(s) if MK2 | Image ID(s) if not MK2 | Meter | Play | Help | Next |
|---|---|---|---|---|---|---|---|---|
| 06_1 | E | `ag06_1` | `AG06MK2_1` | `AG06_1` | shown, `METER_CH1_Input` | – | – | NEXT → 06_2 |
| 06_2 | E | `ag06_2` | `AG06MK2_2` | `AG06_2` | shown | – | – | NEXT → 06_3 |
| 06_3 | E | `ag06_3` | `AG06MK2_3` | `AG06_3` | shown | – | – | NEXT → 06_4 |
| 06_4 | R | (5.6) | – | – | – | – | – | NEXT → 06_5 |
| 06_5 | E | `ag06_4a`, `ag06_4b` | `AG06MK2_4`, `AG06MK2_5` | `AG06_4`, `AG06_5` | hidden | yes | yes | CLOSE → close popup |

Recording pages wire: start → `audioRecorder.startRecord()`, stop → `audioRecorder.stopRecord()`. Final pages wire: play → `audioPlayer.playSound()`, stop → `audioPlayer.stopSound()`.

**Image files.** The QML only names provider IDs. The `image/` folder holds 24 files that line up one-to-one by name **(mapping inferred; the provider is C++)**:

| Provider ID | File |
|---|---|
| `AG01_1` … `AG01_4` | `image/SoundTest_01_1.svg` … `SoundTest_01_4.svg` |
| `AG03_1` … `AG03_5` | `image/SoundTest_03_1.svg` … `SoundTest_03_5.svg` |
| `AG03MK2_1` … `AG03MK2_5` | `image/SoundTest_03mk2_1.svg` … `SoundTest_03mk2_5.svg` |
| `AG06_1` … `AG06_5` | `image/SoundTest_06_1.svg` … `SoundTest_06_5.svg` |
| `AG06MK2_1` … `AG06MK2_5` | `image/SoundTest_06mk2_1.svg` … `SoundTest_06mk2_5.svg` |

All 24 SVGs have viewBox 238 x 238 and are distinct files. `SoundTest_03_3.svg` exists but no page requests `AG03_3`.

### 5.5 ExplanationPage

Layout (inside the popup; `topMargin` 40 leaves room for the close/help buttons):

- Portrait: grid 2 rows x 1 column — image area on top, text area below. Both stretch equally, so each gets about half the height. Row spacing is the Qt default (5) **(default, not in source)**; column spacing 10.
- Landscape: 1 row x 2 columns — image left, text right; image area right margin 0 and bottom margin 20.
- Image area: left/right margins 20. Holds one image item per entry of the page's image list, each filling the area, aspect-fit, loaded asynchronously.
- Text area contents:
  - Explanation text box: top margin 20, left/right 20, bottom = top of NEXT button − 10. One text item per entry of the page's text list, each filling the box, style `SoundTestExplain` (white 14 pt), word-wrapped, top-left aligned.
  - Play button (final pages only): 140 x 50, centred in the text area, transparent with a 2 px `#ffffff` border, radius 25, label style `SoundTestRecordingExplain` (white 18 pt bold), opacity 0.3 while pressed.
  - Meter (pages with meter shown): 230 x 42, horizontally centred, bottom = top of NEXT button − 10 (it overlaps the bottom of the text box). See 5.7.
  - NEXT button: as on the intro page (bottom 20, sides 12, height 40); label "NEXT" or "CLOSE".
- Help button (final pages only): 40 x 40 circle at top-left of the page (8 px margins), transparent with 1 px `#ffffff` border, containing a bold 26 pt white "？" (full-width question mark, U+FF1F); the glyph dims to 0.3 opacity while pressed. Click opens the system browser at:
  - `https://manual.yamaha.com/pa/live_streaming/ag01/` when `ConnectionWatcher.connectedAG01`;
  - `https://manual.yamaha.com/pa/live_streaming/ag03_06/` otherwise.

Image/text rotation:

- On creation the first image and first text have opacity 1, the rest 0. All have a 500 ms opacity animation.
- A 3000 ms repeating timer, started when the page is created, advances both lists: the item currently at opacity 1 goes to 0 and the next one (wrapping to the first) goes to 1. With one-item lists nothing visibly changes. On the final pages this alternates step "a" (text + image) and step "b" every 3 s with a 0.5 s cross-fade.

Play button state machine:

| State | Label | Click → | On entering |
|---|---|---|---|
| initial / `"stateReady"` | "Playback" | `"statePlaying"` | (on entering `stateReady` from playing) emit stop → `audioPlayer.stopSound()` |
| `"statePlaying"` | "Stop" | `"stateReady"` | emit play → `audioPlayer.playSound()` |

Nothing in the QML returns the button to "Playback" when playback ends by itself; it stays on "Stop" until clicked.

### 5.6 RecordingPage

Constant: recording time 5000 ms. A 20 ms repeating timer adds 20 to an elapsed counter and repaints the progress arc; when the counter equals exactly 5000 (250 ticks) the page enters the completed state.

Layout (same grid scheme as 5.5: top margin 40; portrait 2 rows, landscape 2 columns with image-area bottom margin 20):

- Upper area:
  - Status text at the top, full width, centred, wrapped, 10 px top and bottom padding, style `SoundTestRecordingExplain` (white 18 pt bold).
  - Progress ring below it: a square canvas (side = remaining height), horizontally centred.
    - Back ring: full circle, centre = canvas centre, radius = (side − 24)/2, stroke 12 px `#333333`.
    - Front arc: same radius and width, colour `#e46158`, round caps, starts at 12 o'clock (−π/2) and sweeps clockwise by `elapsed/5000 x 2π`. When elapsed is 0 it sweeps π/360 (0.5°) so a dot is visible (comment: "draw a little").
- Lower area:
  - Hint text (style `SoundTestExplain`, centred both ways, wrapped, 20 px side margins) filling the space above the record button; **visible only in the ready state**: "Record for 5 seconds. Continue speaking into the microphone."
  - Record button: 140 x 50, centred, transparent with 1 px `#ffffff` border, radius 25, label white 18 pt bold, opacity 0.3 while pressed.
  - NEXT button (bottom 20, sides 12, height 40; label "NEXT"): **visible only in the completed state**.

State machine:

| State | Status text | Record button label | Record button click | NEXT |
|---|---|---|---|---|
| `"stateReady"` (initial) | "Record your own voice." | "Start recording" | → recording | hidden |
| `"stateRecording"` | "Recording" | "Stop" | → ready | hidden |
| `"stateCompleted"` | "Completed" | "re-recording" | → ready, then immediately → recording | shown → next page |

Actions on entering a state (not run for the initial state at page creation **(inferred: Qt skips transitions for the initial state)**):

| Entering | Actions |
|---|---|
| ready | stop the 20 ms timer; elapsed = 0; repaint arc; emit rec-stop → `audioRecorder.stopRecord()` |
| recording | start the 20 ms timer; emit rec-start → `audioRecorder.startRecord()` |
| completed | stop the timer (arc stays full); emit rec-stop → `audioRecorder.stopRecord()` |

Notes:

- Stopping early returns to ready with no way forward; only a full 5 s take reveals NEXT.
- "re-recording" therefore produces the call sequence `stopRecord()` (again), then `startRecord()`.
- The 5 s is measured by UI timer ticks, not by the audio objects. No recorded-length, file path, or level information crosses the QML boundary.
- There is no level meter on the recording page.

### 5.7 SoundTestInputMeter

- Reads `YQMeterDataAccessor.value()` (accessor's `meterDataID` defaults to `YQMeterID.METER_CH1_Input`; AG01 pages set `YQMeterID.METER_CH1_Output_AG01`) every time `updateMeter()` is called — i.e. every 50 ms while its page is the current page. The raw value is shown as-is: no smoothing, peak hold or decay in the QML.
- Thresholds (source comments in quotes):

| Constant | Value | Comment |
|---|---|---|
| `maxQuietLine` | 0x55 (85) | "−41 dB — maximum of 'low'" |
| `maxJustLine` | 0x78 (120) | "−6 dB — maximum of 'good'" |
| `maxLoudLine` | 0x7f (127) | "peak — maximum of 'loud'; never exceeded" |

- Appearance: 230 x 42 rectangle `#444444`, radius 4. Inside, margins left 18, right 18, top 6, bottom 8; three equal-width segments side by side with 2 px gaps (each about 63.3 px wide). Each segment has a label centred at its top (style `SoundTestInputMeterTitle`, white 13 pt) and a 5 px high bar at its bottom: black (`#000000`) track with a coloured fill growing from the left.

| Segment | Label | Fill colour | Fill fraction for level L |
|---|---|---|---|
| 1 | "Low" | `#feec3a` | L ≥ 85 → 1; else L / 85 |
| 2 | "Good" | `#26ac49` | L ≥ 120 → 1; L < 85 → 0; else (L − 85) / 35 |
| 3 | "Loud" | `#e7625e` | L ≥ 127 → 1; L < 120 → 0; else (L − 120) / 7 |

---

## 6. Offline/online behaviour, alerts, analytics

### 6.1 Offline (demo) vs online

| Situation | Behaviour in this section |
|---|---|
| Offline | All four areas work and persist their state; preset recalls and the Reverb toggle are still issued to the backend (their effect offline is backend-defined). The nav bar shows a "DEMO" badge and lets the user pick a demo model, which calls `ConnectionWatcher.setDemoModelName(...)` (other agent); the microphone area follows `ConnectionWatcher.connectedAG01` either way. |
| Offline, Sound Check clicked | Alert "Cannot be used offline" / "connect to AG." (unless `QML_DEBUG`). |
| Goes online while Simple mode is showing | `PARAM_CH1_CompEqOn` is set to true (`LayoutView`). No QML-side preset recall. |
| Goes offline while the Sound Check popup is open | Popup closes; its audio objects are destroyed and the page stack resets. |
| `connectedAG01` becomes true | Dynamic and Headset buttons and labels hide; mic title becomes empty; Condenser is selected; preset recall (if Simple mode is showing). |
| Console file loaded while in Simple mode | App is forced to Detail mode (`LayoutView`). |
| Window close while online | Exit confirmation alert in `main.qml` (other agent). Offline: closes immediately. |

### 6.2 Alerts raised from this section

`AGAlert.open(title, message, rejectTitle = OK, acceptTitle = "", rejectedAction, acceptedAction, checkboxTitle)`; a button with an empty title is hidden.

| Where | Title | Message | Buttons | Action |
|---|---|---|---|---|
| Sound Check button, offline | "Cannot be used offline" | "connect to AG." | OK | none |
| Sound Check intro NEXT, mic access denied | "Access to the microphone is not allowed" | "Please allow access to the microphone from the settings screen." | OK | OK → `permissionAccessor.openAppSettings()` |

Related, raised by the nav bar when leaving Detail for Simple: title "The Preset setting value changes. Are you sure?", empty message, Cancel / OK; OK sets `detailMode = false`, which triggers the preset recall.

### 6.3 Analytics

There are **no** `FirebaseAnalyticsService` calls anywhere under `view/simple/` — Sound Check, preset selection and the Reverb toggle send no events.

The calls that involve Simple mode are in `main.qml`:

| Call | When |
|---|---|
| `FirebaseAnalyticsService.sendScreenViewEvent(isSimple, isPortrait)` with `isSimple = !layoutView.detailMode`, `isPortrait = (AGScreen.orientation === AGScreen.Portrait)` | `AGScreen.ready` changes; orientation changes (if ready); `detailMode` changes (if ready); after the first-run EULA is accepted |
| `FirebaseAnalyticsService.sendDeviceConnectedEvent(ConnectionWatcher.deviceModelName, ConnectionWatcher.firmwareVersion)` | `online` becomes true; at startup if already online; after EULA acceptance if online |
| `FirebaseAnalyticsService.initialize()` | at startup if `firstLunchFinished` is already true; otherwise when the EULA is accepted |
| `FirebaseAnalyticsService.setEnabled(bool)` | opt-out switch in the menu (`view/menu/optout/OptoutView.qml`) |

---

## 7. Appendix — backend interface used by this section

The QML imports `com.yamaha.ag2nd 1.0` and `com.yamaha.yqframework 1.0`. Which module registers each type is deduced from files that import only one of them; "?" means every file that uses the type imports both, so the module is a guess (the `YQ` prefix suggests yqframework).

Names that do **not** appear anywhere in this scope: `ParameterID`, `PresetList`, `AGProductInfo` (the last is used only in `main.qml` and `NavigationBar.qml`). The parameter and meter ID enums are called `YQParamID` and `YQMeterID`.

### 7.1 Singletons / context objects

| Name (module) | Member | Kind | Used how | Inferred meaning |
|---|---|---|---|---|
| `SimpleModePresetData` (ag2nd) | `recall(vocal, mic, content)` | method | `recall(vocalArea.vocalPitchType, micArea.microphoneType, contentArea.contentType)` | Load the matching `ch1_easy_lib_system_NN` preset and apply it to the device/parameter store |
| | `VocalPitchLow`, `VocalPitchMiddle`, `VocalPitchHigh` | enum values (source comment calls the enum `SimpleModePresetData.VocalPitch`) | slider `from` / default / `to`; bind tables | Numeric values unknown; must be three consecutive integers for the slider to work |
| | `MicrophoneTypeDynamic`, `MicrophoneTypeCondenser`, `MicrophoneTypeHeadset` | enum values | `microphoneType` | |
| | `ContentTypeSpeech`, `ContentTypeSing` | enum values | `contentType` | |
| `DetailModePresetData` (ag2nd) | `channel1.currentPresetIndex` | writable property | set to 0..17 (AG03/06) or 0..5 (AG01) after each recall | Selected entry in Detail mode's CH1 preset list (list is model-filtered) |
| `ConnectionWatcher` (ag2nd) | `online` | bool property + `onlineChanged` signal | gate Sound Check; close popup; `connectedMK2()`; CompEQ force | Device connected |
| | `connectedAG01` | bool property + `connectedAG01Changed` signal | hide mic buttons, force Condenser, choose bind table, Sound Check branch, help URL, create `AudioInput` | Connected (or demo) model is AG01 |
| | `connectedAG03`, `connectedAG06` | bool properties | Sound Check branch | Model family is AG03 / AG06 (first generation or MK2) |
| | `connectedAG1st` | bool property | `connectedMK2() = !connectedAG1st` when online | Connected unit is a first-generation AG03/AG06 |
| | `deviceModelName`, `firmwareVersion`, `setDemoModelName(name)` | properties / method | only outside this scope (`main.qml`, `NavigationBar.qml`) | |
| `AGScreen` (ag2nd) | `orientation`, enum `AGScreen.Portrait`, `AGScreen.Landscape` | property / enum | layout states in SimpleModeView, SoundArea, ExplanationPage, RecordingPage | |
| | `safeAreaLeftMargin`, `safeAreaRightMargin`, `safeAreaTopMargin`, `safeAreaBottomMargin` | real properties | grid margins; popup size | Presumably 0 on macOS |
| | `ready` + `readyChanged` | bool property / signal | (`LayoutView`) initial preset recall | |
| | `optimizePointSize(pointSize, 72)` | method | (`AGText`) every font size | DPI normalisation |
| | `window` | property | (`main.qml`) set to the root window | |
| `YQParamID` (yqframework) | `PARAM_CH1_EffectSendOn` | enum value | Reverb button | CH1 reverb send on/off (preset column `Effect1.On`, by name) |
| | `PARAM_CH1_CompEqOn` | enum value | (`LayoutView`) forced true on connect in Simple mode | CH1 Comp/EQ master on (preset column `CompEQ.On`, by name) |
| | `PARAM_DUMMY` | enum value | (`AGText`) "no parameter bound" sentinel | |
| `YQMeterID` (?) | `METER_CH1_Input` | enum value | default meter in Sound Check (AG03/AG06) | CH1 input level, 0..0x7f |
| | `METER_CH1_Output_AG01` | enum value | Sound Check meter on AG01 pages | AG01-only meter point, available only over USB audio (per comment) |
| `FirebaseAnalyticsService` (?) | see 6.3 | | not used in this scope | |
| `QML_DEBUG` | — | context property (bool) | open Sound Check offline; window size in `main.qml` | Debug-build flag; false in release |
| image provider `cacheprovider` | `image://cacheprovider/<ID>` | image provider | IDs in 5.4 | Serves (cached, rasterised) Sound Check SVGs |

### 7.2 Instantiable types

| Type (module) | Member | Kind | Used how | Inferred meaning |
|---|---|---|---|---|
| `YQParameterAccessor` (yqframework) | `paramID` | property | `YQParamID.PARAM_CH1_EffectSendOn`; `YQParamID.PARAM_CH1_CompEqOn` | Parameter this accessor is bound to |
| | `value(type)` | method | `value(YQParameterAccessor.BOOL)`; (`AGText`) `value(YQParameterAccessor.STRING)` | Read current value in the requested representation |
| | `setValue(v)` | method | `setValue(!on)`; `setValue(true)` | Write value (and send to device) |
| | `valueChanged` | signal | refresh Reverb display | Fired for individual parameter changes, **not** for bulk changes from preset/console-file load (per `LayoutView` comment) |
| | `BOOL`, `STRING` | enum values | argument to `value()` | |
| `YQMeterDataAccessor` (yqframework?) | `meterDataID` | property | `YQMeterID.METER_CH1_Input` (default) or `METER_CH1_Output_AG01` | |
| | `value()` | method | polled every 50 ms | Latest meter value; compared against 0x55 / 0x78 / 0x7f |
| `YQSystemEvent` (yqframework?) | `presetRecalled`, `consoleFileLoaded` | signals | (`LayoutView`) `updateUI()` fan-out; force Detail mode | Bulk-load completion notifications |
| `PermissionAccessor` (?) | `requestAudioAccess()` | method → bool | on intro NEXT | Check/request microphone permission; returns synchronously |
| | `openAppSettings()` | method | on alert OK | Open the OS privacy settings |
| `AudioInput` (?) | (construction) | — | created on popup show only if `connectedAG01`; destroyed on hide | |
| | `openAG()` | method | intro NEXT on AG01 | Open the AG as a USB audio input so the AG01 meter value can be computed from the audio stream |
| `AudioRecorder` (?) | `startRecord()`, `stopRecord()` | methods | RecordingPage start/stop (see 5.6 for exact call order) | Record from the AG's USB audio input to an internal buffer/file |
| `AudioPlayer` (?) | `playSound()`, `stopSound()` | methods | final page Playback / Stop | Play the last recording to the AG's USB audio output |

No properties or signals of `AudioInput`, `AudioRecorder` or `AudioPlayer` are read by the QML.

### 7.3 Settings keys (Qt `Settings`, no category)

| Key | Type | Default | Owner |
|---|---|---|---|
| `vocalPitchSliderValue` | number (slider value = a `VocalPitch*` enum value) | `VocalPitchMiddle` | VocalPitchArea |
| `dynamicChecked` | bool | false | MicrophoneArea |
| `condenserChecked` | bool | true | MicrophoneArea |
| `headsetChecked` | bool | false | MicrophoneArea |
| `speechChecked` | bool | false | ContentArea |
| `singChecked` | bool | true | ContentArea |
| `modeButtonChecked` | bool (true = Detail mode) | false | NavigationBar (context) |

The Reverb state and anything in Sound Check are not persisted by the QML.

---

## 8. User-visible strings

"Source" is the `qsTr` text in the QML. The app ships `lang/lang_en_US.qm`, `lang_ja_JP.qm`, `lang_zh_CN.qm`; where the English file has no translation the source text is shown. The right-hand columns were decoded from those `.qm` files.

### 8.1 Main Simple screen

| Context | Source | Shown in English | Japanese | Chinese |
|---|---|---|---|---|
| VocalPitchArea | What is vocal pitch? | What is your voice range? | あなたの声は？ | 您的声音范围？ |
| VocalPitchArea | Low | Bass/Tenor | バス/テナー | 低音/次中音 |
| VocalPitchArea | Middle | Alto | アルト | 中音 |
| VocalPitchArea | High | Soprano | ソプラノ | 高音 |
| MicrophoneArea | Which type is your microphone? | Is your microphone: | お使いのマイクは？ | 话筒类型 |
| MicrophoneArea | Dynamic | Dynamic | ダイナミック | 动圈话筒 |
| MicrophoneArea | Condenser | Condenser | コンデンサー | 电容话筒 |
| MicrophoneArea | HeadSet | HeadSet | ヘッドセット | 耳麦 |
| ContentArea | What is your content? | Do you plan to: | 使い方はどちら？ | 声音内容 |
| ContentArea | Speech | Talk | 話す | 语音 |
| ContentArea | Sing | Sing | 歌う | 唱歌 |
| AGSoundTestButton | Sound Check | Sound Check | サウンドチェック | 检查试听 |
| AGSoundTestButton | Cannot be used offline | Cannot be used offline | オフラインでは使用できません | 此功能不可脱机使用 |
| AGSoundTestButton | connect to AG. | connect to AG. | AGと接続してください。 | 请连接到您的AG。 |
| AGReverbButton | Reverb | Reverb | リバーブ | 混响 |
| AGReverbButton (literal) | OFF / ON | OFF / ON | OFF / ON | OFF / ON |
| AGAlert | OK | OK | OK | 好 |
| AGAlert | Cancel | Cancel | キャンセル | 取消 |

### 8.2 Sound Check

| Context | Source | Shown in English | Japanese | Chinese |
|---|---|---|---|---|
| SoundTestMain | By recording and playing back your own voice, you can check and adjust the volume of your own voice being delivered. | By recording and playing back your own voice, you can hear and adjust the volume of your own voice that you would be broadcasting. | 自分の声を録音・再生し、調整後の音を確認できる機能です。配信前の確認にお使いください。 | 通过播放已录制的声音，您可以检查和调整您声音的音量。 |
| SoundTestMain / ExplanationPage / RecordingPage | NEXT | NEXT ＞＞ | 次へ ＞＞ | 下一步 ＞＞ |
| SoundTestMain | CLOSE | CLOSE | 閉じる | 关闭 |
| SoundTestMain | Access to the microphone is not allowed | (source text) | マイクへのアクセスが許可されていません。 | 麦克风不可用 |
| SoundTestMain | Please allow access to the microphone from the settings screen. | (source text) | 設定画面からマイクへのアクセスを許可してください。 | 请在“设置”中开启使用权限。 |
| SoundTestMain | ag01_1 | Set the MIC GAIN switch to the MID position. | MIC GAIN スイッチを MID の位置に合わせます。 | 使用话筒试音，调整Level旋钮，请确保下方的电平表指示在合适的范围内。 |
| SoundTestMain | ag01_2 | While speaking into the microphone, adjust the volume using the level knob so that the level indicator below is in the proper range. | マイクに向かい声を出しながら下のレベルメーターが適正範囲になるように、マイクのレベルツマミを調節します。 | 调整Level旋钮，请确保下方的电平表指示在合适的范围内。 |
| SoundTestMain | ag01_3a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| SoundTestMain | ag01_3b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| SoundTestMain | ag03_1 | Set the level fader to the position indicated by the bold line. | レベルフェーダーを太線の位置に合わせます | 请将Level推子推至粗线所标注的位置 |
| SoundTestMain | ag03_2 | While speaking into the microphone, turn the GAIN knob clockwise until the PEAK LED lights up in red momentarily. | マイクに向かい声を出しながら PEAK LED が一瞬赤く点灯する程度まで GAIN ツマミを右に回します。 | 使用话筒试音，并向右旋转GAIN旋钮，直到在最大声演唱或演奏时，对应PEAK灯短促闪烁。 |
| SoundTestMain | ag03_3 | Adjust the level fader so that the level indicator below is in the proper range. | 下のレベルメーターが適正範囲になるように、レベルフェーダーを調節します。 | 调整Level推子和GAIN旋钮，请确保下方的电平表指示在合适的范围内。 |
| SoundTestMain | ag03_4a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| SoundTestMain | ag03_4b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| SoundTestMain | ag06_1 | Set the microphone level knob to the 3 o'clock position. | マイクのレベルツマミを3時の位置に合わせます。 | 请将Level旋钮旋转至3点钟位置。 |
| SoundTestMain | ag06_2 | While speaking into the microphone, turn the GAIN knob clockwise until the PEAK LED lights up in red momentarily. | マイクに向かい声を出しながら PEAK LED が一瞬赤く点灯する程度まで GAIN ツマミを右に回します。 | 使用话筒试音，并向右旋转GAIN旋钮，直到在最大声演唱或演奏时，对应PEAK灯短促闪烁。 |
| SoundTestMain | ag06_3 | Adjust the level knob so that the level indicator below is in the proper range. | 下のレベルメーターが適正範囲になるように、レベルツマミを調節します。 | 调整Level和 GAIN 旋钮，请确保下方的电平表闪烁在适当的范围内。 |
| SoundTestMain | ag06_4a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| SoundTestMain | ag06_4b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| ExplanationPage | Playback | Playback | 再生 | 回放 |
| ExplanationPage | Stop | Stop | 停止 | 停止 |
| ExplanationPage (literal) | ？ | ？ | ？ | ？ |
| RecordingPage | Record your own voice. | Record your own voice. | 録音を開始します。 | 录制您的声音。 |
| RecordingPage | Record for 5 seconds. Continue speaking into the microphone. | Record for 5 seconds. Keep talking into the microphone. | 5秒間録音します。マイクに向かって話し続けてください。 | 请面对话筒，进行5秒录制。 |
| RecordingPage | Start recording | Start Rec | 開始 | 开始录音 |
| RecordingPage | Stop | Stop | 停止 | 停止 |
| RecordingPage | re-recording | Re-Rec | 再録音 | 再次录音 |
| RecordingPage | Recording | Recording | 録音中 | 再录一次 |
| RecordingPage | Completed | Completed | 録音を完了しました。 | 停止 |
| SoundTestInputMeter | Low | Low | 小さい | 偏小 |
| SoundTestInputMeter | Good | Good | 適正 | 适中 |
| SoundTestInputMeter | Loud | Too Loud | 大きい | 偏大 |

Related string outside this scope: NavigationBar "The Preset setting value changes. Are you sure?" → English "CH1 and reverb settings will be changed. Is it OK?".

The Chinese strings are reproduced as shipped; several do not match the English meaning (for example `ag01_1`, RecordingPage "Recording" and "Completed").

---

## 9. Open questions

1. **Preset selection inside C++.** `SimpleModePresetData.recall(vocal, mic, content)` chooses the `ch1_easy_lib_system_NN.csv` file. The file column in table 3.2 is inferred from the preset names; confirm the index formula in the binary, and what `recall` does when the mic is not Condenser on an AG01.
2. **Enum numeric values** of `SimpleModePresetData.VocalPitch*`, `MicrophoneType*`, `ContentType*` (they determine what is stored in `vocalPitchSliderValue`) and whether Low < High or High < Low numerically.
3. **What a recall sends**: which parameters, in what order, how the CSV columns (and the `Rev.*` reverb block, `Pan1`, `FXSend1`) map to parameter IDs and units, and whether anything is sent while offline.
4. **Recall on connect.** The QML does not recall the Simple preset when `online` becomes true (only CompEQ is forced on). Does the C++ side push the Simple preset, or does `AGScreen.ready` toggle on connect?
5. **Startup ordering**: when `AGScreen.ready` fires relative to Settings restore, and whether a stored Dynamic/Headset selection can survive on an AG01 that is already connected at launch (the forced Condenser only runs on the `connectedAG01Changed` signal).
6. **Animated backgrounds.** Confirm on the running app that they are still images (section 4.2) and what the sine-wave background actually looks like (its amplitude depends on the number of canvas repaints).
7. **Qt Quick Controls style** in use (set in C++ or defaulted). It determines the slider's padding (assumed 6 px), default layout spacing (assumed 5 px) and the `StackView` page-change animation in Sound Check.
8. **`cacheprovider` image provider**: confirm the ID → `SoundTest_*.svg` mapping and the raster size. Is page 03_3 showing `AG03_2` for first-generation AG03 intentional (`SoundTest_03_3.svg` is otherwise unused)?
9. **Audio objects**: for `AudioRecorder`, `AudioPlayer`, `AudioInput` — which audio device, sample format, where the recording is kept, what `stopRecord()` does when called twice or without a start, whether `playSound()` loops or stops by itself after 5 s, and what happens to playback when the popup closes mid-play.
10. **`PermissionAccessor.requestAudioAccess()`** returns a bool synchronously in the QML; on macOS the first call normally shows an asynchronous system prompt. What does it return on first use, and what does `openAppSettings()` open on macOS?
11. **Meters**: scale and update rate of `YQMeterID.METER_CH1_Input` (0..0x7f assumed; comments give 0x55 = −41 dB, 0x78 = −6 dB) and how `METER_CH1_Output_AG01` is computed from USB audio.
12. **`ConnectionWatcher` semantics**: exact meaning of `connectedAG03` / `connectedAG06` / `connectedAG1st` for MK2 vs first-generation units, and their values in demo mode.
13. **`ModelBitmap` / `Category`** columns in the presets: bit assignment (bit 0 = AG01 is a guess).
14. **`AGScreen` on macOS**: safe-area margins (assumed 0), `optimizePointSize` (assumed identity at 72 dpi), and whether `orientation` can ever be Landscape on desktop.
15. **Settings storage**: organisation/application name and file location for the Settings keys in 7.3.

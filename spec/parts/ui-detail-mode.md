# AG Controller 1.0.2 — Detail mode UI specification

Source: extracted QML under `qrc/view/detail/**` (all 30 files read completely), plus `qrc/main.qml`, `qrc/view/LayoutView.qml`, `qrc/view/NavigationBar.qml`, and the shared widgets the Detail files instantiate (`AGText`, `AGLevelMeter`, `EditMark`, `Triangle`, `Cross`, `VArrow`, `RoundedRectangle`, `AGScrollBar`, `Timeout.js`), plus `qrc/preset/{ch1,ch2,rev}_detail_lib_system_*.csv`.

Conventions used in this document:

- "px" means Qt logical pixels (points on macOS). Coordinates are x right, y down, origin at the top-left of the item being described.
- Colours are written as in the source. Qt's 8-digit form is `#AARRGGBB` (alpha first). Example: `#30ffffff` is white at alpha 0x30/255 = 19 %.
- "Portrait reference" means the macOS release window: 375 x 720, `AGScreen.orientation === AGScreen.Portrait`, all `AGScreen.safeArea*Margin` assumed 0 (assumption, see Open questions). Numbers marked "≈" depend on font metrics or on Qt's layout engine and were calculated, not read from the source.
- "Backend" means the C++ objects exposed to QML (see section 7). Anything the QML obtains from the backend at run time (ranges, steps, strings, curve points) is flagged as such; it is not in the QML.
- Enum spellings are exactly as in the QML, including the typo `maximuim()`.
- The parameter enum is called `YQParamID` in the QML (not `ParameterID`), the meter enum `YQMeterID` (not `MeterDataID`), and the EQ calculator's QML type name is `YQEqGraphCalc` (lower-case "q"; the C++ class in the symbol table is `YQEQGraphCalc`).

---

## 1. Screen structure

### 1.1 Where Detail mode sits in the app

- `main.qml` creates one `Window` titled "AG Controller", fixed at 375 x 720 in release builds (320 x 568 and resizable when the C++ context flag `QML_DEBUG` is true). On macOS the window has title, minimise and close buttons only.
- `LayoutView` fills the window. From top to bottom: `NavigationBar` (height `44 + safeAreaTopMargin`), then two stacked full-size siblings below it: `SimpleModeView` and `DetailOverview` (the Detail mode root). Only one is shown; the other has opacity 0 and `visible` false (`visible: opacity != 0`).
- Mode is `navigationBar.detailMode` (bool, persisted through `Qt.labs.settings` as `modeButtonChecked`). The navigation bar's right-hand button reads "Detail" while in Simple mode and "Simple" while in Detail mode. Simple to Detail switches immediately. Detail to Simple first shows an alert (title `qsTr("The Preset setting value changes. Are you sure?")`, empty message, buttons Cancel / OK); only OK switches. (The navigation bar is another section's scope; listed here because it is the only way in and out of Detail mode.)
- Switching cross-fades the two views: opacity 0↔1 over 200 ms (linear `NumberAnimation`), disabled until the persisted settings have loaded so that start-up shows no fade.
- In Detail mode the navigation bar is black (`#000000`) with white content.
- When Detail mode is entered (`detailMode` becomes true) `DetailOverview.updateUI()` is called. When it is left, `SimpleModeView.recallPreset()` is called (this overwrites DSP settings, hence the alert).
- Loading a console file while in Simple mode forces `detailMode = true` (`YQSystemEvent.onConsoleFileLoaded`).

### 1.2 Screen inventory

| Screen | QML root | How it is reached |
|---|---|---|
| Overview | `DetailOverview` | Detail mode itself. Three stacked sections: CH 1, CH 2, Reverb. |
| Channel editor, CH 1 | `DetailMainView { channel: 1 }` inside a `DetailPopup` | Tap COMP thumbnail, EQ thumbnail or the preset strip of CH 1. |
| Channel editor, CH 2 | `DetailMainView { channel: 2 }` inside a `DetailPopup` | Tap COMP, EQ, AMP SIM thumbnail or the preset strip of CH 2. |
| Reverb editor | `ReverbMainView` inside a `DetailPopup` | Tap the reverb graph or the reverb preset strip. |
| Preset list | `PresetListView` inside a Qt Quick Controls `Popup` | "PRESETS" pill button in a channel editor or the reverb editor; also opened automatically when the editor was entered through a preset strip. |

There is no separate HPF editor. The high-pass filter is band "H" (band 5) of the EQ editor plus an "HPF" on/off switch in the EQ editor header.

The channel editor has three tabs sharing the lower part of the screen: COMP (`CompEditorLayout`), EQ (`EQEditorLayout`) and, for CH 2 only, AMP SIM (`GAmpEditorLayout`).

All three editors are created once at start-up and kept alive; opening and closing only slides them.

### 1.3 Navigation

| Gesture (overview) | Effect |
|---|---|
| Tap CH n preset strip (icon, name, the strip above the thumbnails) | `chNDetailPopup.openWith(GraphType.Comp, true)`: select COMP tab, slide editor up, then after a 200 ms timer open the preset list popup. |
| Tap CH n COMP thumbnail | `openWith(GraphType.Comp)` |
| Tap CH n EQ thumbnail | `openWith(GraphType.EQ)` |
| Tap CH 2 AMP SIM thumbnail | `openWith(GraphType.GAmp)` |
| Tap Reverb preset strip | `reverbPopup.openWith(true)`: slide editor up, preset popup after 200 ms. |
| Tap Reverb graph | `reverbPopup.openWith()` |

Inside an editor:

- The X button (top right) emits `closeButtonClicked`, which calls `close()` on the hosting `DetailPopup` (slides down).
- Tabs are the thumbnails in the strip under the header (channel editor only). Selecting a tab switches the lower area instantly (opacity 1/0, no animation). The tab is re-selected by `selectGraph()` every time the editor is opened; the selected EQ band and the preset list scroll position persist between openings.
- The "PRESETS" pill toggles the preset popup (`popup.visible ? close() : open()`).
- The preset popup closes on: press outside it or Escape (Qt default `closePolicy`), orientation change (a `Transition.onRunningChanged` hook), or the editor becoming invisible (`onVisibleChanged`, channel editor only). Selecting a preset does not close it.
- When an AG01 becomes the connected model the CH 2 section is hidden and the CH 2 editor is force-closed (`channel2.onVisibleChanged: ch2DetailPopup.close()`).

`DetailPopup` is a home-made full-window overlay, not a Qt `Popup` (translated source comment: a real Popup made the open/close animation stutter on low-end devices such as the iPhone SE). It is parented to `Overlay.overlay`, i.e. it fills the whole window including the navigation bar area, so an open editor is 375 x 720 and hides the navigation bar. Its content container starts at `y = height` (off-screen, item invisible) and has two states, "Visible" (`y: 0`) and "Invisible" (`y: height`). A full-size `MouseArea` swallows presses so nothing underneath can be clicked.

Timeout quirk worth preserving or fixing consciously: `Timeout.js::setTimeout(func, delayTime)` ignores its `func` argument and always calls `popup.open()` of the importing component. So the `if (root.visible)` guard written in `DetailMainView.openPresetListView` never runs; the popup simply opens `delayTime` (200) ms later.

### 1.4 Overview screen layout (`DetailOverview`)

Root: `Rectangle`, colour `#25282a`, fills the area under the navigation bar (portrait reference: 375 x 676).

`GridLayout` filling the root with `bottomMargin: 20 + safeAreaBottomMargin`; `columnSpacing: 1`, `rowSpacing: 0`.

| | Portrait | Landscape |
|---|---|---|
| Grid | 1 column, 3 rows | 3 columns, 1 row; `bottomMargin: 4 + safeBottom`, `leftMargin: safeLeft`, `rightMargin: safeRight` |
| CH 1 (`ChannelLayout channel:1`) | width = grid width, height = 36 % of grid height | grid.width/3 x grid.height |
| CH 2 (`ChannelLayout channel:2`) | same, 36 % | grid.width/3 x grid.height |
| Reverb (`ReverbLayout`) | 28 % | grid.width/3 x grid.height |
| `ag01Space` (empty filler, `fillWidth`/`fillHeight`) | visible only when `ConnectionWatcher.connectedAG01` | same |

Portrait reference: grid 375 x 656; CH 1 at y 0, height 236.16; CH 2 at y 236.16, height 236.16; Reverb at y 472.32, height 183.68; 20 px of background below. With an AG01, CH 2 is skipped by the layout: CH 1, then Reverb directly under it, then the filler takes the remaining 236.16 px at the bottom.

#### 1.4.1 Channel section (`ChannelLayout`), size W x H (portrait reference 375 x 236.16)

Background: same colour as the overview root (`#25282a`).

| Element | Geometry | Appearance |
|---|---|---|
| Title | top, horizontally centred, height 32, vertically centred text | text `" CH " + channel + " "` (leading and trailing space), `AGText.Type.DetailModeLayoutTitle`: 18 pt bold `#ffffff` |
| Input meter (`LevelMeterUnit`) | width 26, left margin 4, top and bottom = graph area's | title "IN" (`DetailModeOverviewMeterTitle`: 10 pt `#6d7178`), meter id `METER_CH1_Input` / `METER_CH2_Input` |
| Output meter (`LevelMeterUnit`) | width 26, right margin 4, same vertical extent | title "OUT", `METER_CH1_Output` / `METER_CH2_Output` |
| Graph area | left = input meter right (x 30), right = output meter left (x W-30), top = title bottom (y 32), bottom = parameter column top minus 6 | `Rectangle` `#61646a`; drop shadow offset (0, 5), radius 5, `#80000000` |
| Parameter column | `Column`, left/right margin 12, bottom margin 4, spacing 0, `z: 1` (so slider balloons draw above the graph area) | rows described below |

Portrait reference: parameter column is 351 wide, 68 high (two 34 px rows) at y 164.16; graph area is 315 x 126.16 at (30, 32).

Inside the graph area:

| Element | Geometry | Appearance / behaviour |
|---|---|---|
| Preset icon | 24 x 24, left margin 10, bottom = preset name bottom minus 4 | `DetailModePresetData.channel{1,2}.currentPresetImageSource`, `PreserveAspectFit`, tinted solid white by a `ColorOverlay` (`#ffffff`); opacity 0.6 while the preset strip is pressed |
| Icon bump | circle, diameter 40, same colour as graph area, top margin -12 (sticks out 12 px above the graph area), horizontally centred on the icon | visible only when the icon source string is non-empty |
| Preset name | top = graph area top, left = icon right + 6, right = edit mark left - 4, implicit height (≈22 px) | `DetailModePresetData.channel{1,2}.currentPresetTitle`; `DetailModeOverviewPresetTitle`: 15 pt bold `#ffffff`; elide right; opacity 0.6 while pressed |
| Edit mark (`EditMark`) | 12 x 12, vertically centred on the name, right margin 10 | visible when `presetList.ch1Edited` (CH 1) or `presetList.ch2Edited` (CH 2). See 4.5. |
| Preset strip hit area | from graph area top to the thumbnail row top, full width | click emits `presetClicked` |
| Thumbnail row (`RowLayout`) | top = preset name bottom, left/right/bottom margin 4, spacing 4 | children share the width equally, full row height |

Thumbnails, left to right: `CompGraphLayout` (COMP), `EQGraphLayout` (EQ), `GAmpLayout` (AMP SIM, visible only for channel 2). Each shows opacity 0.6 while pressed and emits `compClicked` / `eqClicked` / `gAmpClicked` on click. Portrait reference sizes: CH 1 two thumbnails ≈151.5 x 100 each; CH 2 three thumbnails ≈99.7 x 100 each.

Parameter rows (`OverviewParameterLayout`, see 2.9):

| Row | Portrait | Landscape |
|---|---|---|
| "PAN" | one-line row, pan slider on `PARAM_CHn_pan` | two-line row |
| "REV SEND" | one-line row, slider on `PARAM_CHn_fxSend`, switch on `PARAM_CHn_EffectSendOn` at the right | two-line row, slider only (`buttonParamID` forced to `PARAM_DUMMY`) |
| "REVERB" | hidden (`visible: false`) | two-line row with only a switch on `PARAM_CHn_EffectSendOn` |

The REV SEND slider uses the "disabled design" (grey fill and grey handle ring) whenever `PARAM_CHn_EffectSendOn` is false. It is a colour change only; the slider stays operable.

#### 1.4.2 Reverb section (`ReverbLayout`), portrait reference 375 x 183.68

| Element | Geometry | Appearance |
|---|---|---|
| Title | top, centred, height 32 | `" Reverb "` (with spaces), 18 pt bold white |
| Graph area | left margin 30 (portrait) or 12 (landscape), top = title bottom, right = meter area left, bottom = parameter column top - 6 | `#61646a`, same drop shadow as channels |
| Meter area | width 26, right margin 4, top/bottom = graph area's | "OUT" label (height 12, bottom-aligned, 10 pt `#6d7178`) above two `AGLevelMeter` bars: L (`METER_Effect_L`) with its right edge 0.5 px left of centre, R (`METER_Effect_R`) with its left edge 0.5 px right of centre; each 8 px wide; background `#000000` |
| Parameter column | left/right margin 12; bottom margin 4 (portrait) or `4 + 2 x rowHeight` (landscape, to line the row up with the channels' rows) | one row "LEVEL": slider on `PARAM_Reverb_DryWet`, no switch |

Inside the graph area: the same preset icon, icon bump, preset name (`DetailModePresetData.reverb.currentPresetTitle` / `.currentPresetImageSource`), edit mark (visible when `presetList.reverbEdited`) and preset strip hit area as a channel section, then one `ReverbGraph` (2.14 / 3.4) with left/right/bottom margin 4 below the name. Clicking the name or strip emits `presetClicked`; clicking the graph emits `reverbClicked`; the graph shows opacity 0.6 while pressed.

Portrait reference: graph area 315 x 107.68 at (30, 32); reverb graph ≈307 x 82.

There is no reverb on/off control in this section. The per-channel REV SEND switch (`PARAM_CHn_EffectSendOn`) is the only on/off.

### 1.5 Channel editor layout (`DetailMainView`), portrait reference 375 x 720

Top to bottom:

1. Header (`topArea`): height `100 + safeTop`, colour `#25282a`.
2. Tab strip (`overviewArea`): height 80 (portrait), colour `#60646A`.
3. Editor area (`detailArea`): rest (540 px), colour `#000000`.

In landscape the tab strip becomes a left column `100 + safeLeft` wide and the editor area is to its right.

A root-level `MouseArea` covers the editor with an empty `onWheel` handler so wheel events cannot reach the overview sliders behind it. (`ReverbMainView` has the `MouseArea` without the wheel handler, so wheel events over empty parts of the reverb editor can reach overview sliders underneath. Likely an oversight.)

Header contents:

| Element | Geometry (portrait reference) | Appearance |
|---|---|---|
| Title | y 0..50, horizontally centred | `" CH 1 "` / `" CH 2 "`; `DetailModeDetailViewTitle`: 21 pt bold `#ffffff` |
| Close button | 40 x 40 at top margin 4, right margin 4 (x 331..371, y 4..44) | 18 x 18 "X" (`Cross`, white, line width 2, round caps, drawn from (2,2)-(16,16) and (16,2)-(2,16) inside its box) placed 14 px from the button's top and right; opacity 0.3 while pressed |
| "PRESETS" label | left margin 12, y 58..88 (top = title bottom + 8, height 30) | `DetailModeDetailTitle`: 15 pt regular `#ffffff` |
| Current-preset pill (`CurrentPresetButton`) | height 28, vertically centred on the label (y 59..87), left = label right + 12, right margin 12 | see 2.12 |

Tab strip contents: a `GridLayout` with margins 10 (left 10 + safeLeft), `columnSpacing`/`rowSpacing` 4; portrait 5 columns x 1 row, landscape 1 column x 5 rows:

| Cell | Portrait size | Notes |
|---|---|---|
| IN meter (`LevelMeterUnit`) | 22 wide, full height (60) | title "IN" (`DetailModeDetailMeterTitle`: 10 pt `#c0c0c0`), `METER_CHn_Input`. Landscape: full width, height 20, horizontal meter. |
| COMP tab | equal share of the remaining width, height 60 | checkable `Button`, checked by default; background `CompGraphLayout` |
| EQ tab | equal share | background `EQGraphLayout` |
| AMP SIM tab | equal share; `visible: channel === 2` | background `GAmpLayout` |
| OUT meter | 22 wide | title "OUT", `METER_CHn_Output` |

Portrait reference tab widths: CH 1 ≈149.5 each; CH 2 ≈98.3 each.

Tab button states: the three buttons form an exclusive `ButtonGroup`. Checked: 2 px white border on top of the thumbnail. Unchecked: thumbnail dimmed by a `#70000000` rectangle. Pressed: whole button opacity 0.6. Under the checked tab a 10 x 10 triangle in the editor-area colour (`#000000`) points up at the tab: top = tab bottom + 2, horizontally centred (in landscape it sits to the right of the tab, pointing left). Triangle size equals the strip's bottom margin (10; `10 + safeBottom` in landscape).

Editor area: `CompEditorLayout`, `EQEditorLayout` and `GAmpEditorLayout` all fill it (right margin `safeRight`); exactly one has opacity 1 according to the checked tab, the others opacity 0 and invisible.

### 1.6 Reverb editor layout (`ReverbMainView`)

Same header as the channel editor (title `"Reverb"` without spaces; same close button, "PRESETS" label and pill bound to `DetailModePresetData.reverb`). No tab strip. The rest (`#000000`, 620 px high in the portrait reference) is one `ReverbEditorLayout`.

### 1.7 Per-model visibility

| Condition | Effect in Detail mode |
|---|---|
| `ConnectionWatcher.connectedAG01` true | CH 2 section hidden, filler shown, CH 2 editor closed; preset lists filtered with `PresetList.AG01` |
| `ConnectionWatcher.connectedAG03` true | all sections shown; preset lists filtered with `PresetList.AG03MK2` |
| `ConnectionWatcher.connectedAG06` true | all sections shown; preset lists filtered with `PresetList.AG06MK2` |
| none of the three true | all sections shown (CH 2 visible because `connectedAG01` is false); preset lists filtered with `PresetList.AG01` |

Nothing else in this scope depends on the model. The AMP SIM thumbnail/tab depends only on the channel number (2).

### 1.8 Fonts and text styles used in this scope

Font family everywhere: `"Noto Sans CJK jp"` (bundled `NotoSansCJKjp-Regular.otf` / `-Bold.otf`). Point sizes go through `AGScreen.optimizePointSize(pt, 72)`, which the source comment says normalises to 72 dpi (so on macOS 1 pt = 1 px). An `AGText` with no style keeps the base 12 pt and the default text colour.

| `AGText.Type` | Size | Weight | Colour | Used for |
|---|---|---|---|---|
| `DetailModeLayoutTitle` | 18 | bold | `#ffffff` | " CH 1 ", " CH 2 ", " Reverb " section titles |
| `DetailModeDetailViewTitle` | 21 | bold | `#ffffff` | editor titles |
| `DetailModeOverviewMeterTitle` | 10 | regular | `#6d7178` | IN/OUT (overview), OUT (reverb editor), GR |
| `DetailModeOverviewGraphTitle` | 11 | regular | `#efefef` | "COMP", "EQ", "AMP SIM" thumbnail captions |
| `DetailModeOverviewPresetTitle` | 15 | bold | `#ffffff` | current preset name on overview |
| `DetailModeDetailMeterTitle` | 10 | regular | `#c0c0c0` | IN/OUT in the editor tab strip |
| `DetailModeDetailPresetTitle` | 11 | regular | set by user | preset tile texts |
| `DetailModeDetailPresetButtonTitle` | 13 | regular | set by user (`#ffffff`) | preset pill text |
| `DetailModeDetailGraphBandTitle` | 15 | bold | set by user | graph handle letters |
| `DetailModeDetailTitle` | 15 | regular | `#ffffff` | "PRESETS", "COMP", "EQ", "HPF", "AMP", "REVERB" headers |
| `Parameter` | 13 | regular | `#ffffff` | row labels and value read-outs |
| `ButtonOnOff_On` / `_Off` | 13 | regular | `#ffffff` / `#888888` | segmented control text |
| `AGSliderBalloonTitle` | 18 | bold | `#000000` | slider value balloon |
| `EditMark` | 0.6 x mark height | bold | `#ffffff` | "E" |
| (none) | 12 | regular | `#6d7178` | pan slider "L" / "R" |

Canvas-drawn graph labels use the CSS-style font string `12px "Noto Sans CJK JP"`.

### 1.9 Colour summary

| Colour | Where |
|---|---|
| `#25282a` | overview background, editor header, slider handle fill |
| `#61646a` | overview graph-area panels |
| `#60646A` | editor tab strip, preset popup background, preset list edge fades |
| `#000000` | editor area, graph backgrounds, default meter background, segmented button fill |
| `#202020` | meter background in the editors (GR meter, reverb OUT meters) |
| `#3c3f43` | slider track |
| `#cfcfcf` / `#666666` | slider fill, normal / "disabled design" |
| `#ffffff` / `#666666` | slider handle ring, normal / "disabled design" |
| `#77c033` / `#505050` | switch track on / off |
| `#505050` | preset pill |
| `#303030`, `#484848` | dropdown background, highlighted dropdown item |
| `#52545b`, `#f0f0f0` | amp-sim dial face; dial border and pointer |
| `#cccccc` / `#888888` | graph handle, selected / unselected; `#222222` / `#ffffff` its letter |
| `#8feb4a` / `#a0d8ffb0` | EQ curve, EQ on / off; fills `#408feb4a` / `#40d8ffb0` |
| `#ead650` / `#a0ffffa0` | compressor curve, comp on / off; fills `#30ead650` / `#30ffffa0` |
| `#30ffffff`, `#a0ffffff` | graph grid lines, graph axis labels |
| `#444444` | graph frame; unselected segmented-button outline |
| `#404040` | reverb graph frame (editor) |
| `#efb254` | gain-reduction bar |
| `#d05848` | level-meter peak lamp and top gradient stop |
| `#51545A` / `#ffffff` | preset tile border, normal / selected; `#26ffffff` selected tile fill |
| `#a0a0a0` | scroll bar thumb |
| `#60000000` | dim layer behind the preset popup |

---

## 2. Controls and custom widgets

### 2.1 Binding model shared by all parameter widgets

Every parameter widget owns a `YQParameterAccessor` and exposes its `paramID` (a `YQParamID` enum value). Common pattern:

- When `paramID` changes: re-read range and value (`refresh`).
- On the accessor's `valueChanged` signal: re-read the value only.
- `updateUI()`: re-read the value only. This exists because (translated comment in `LayoutView`) loading a preset or console file changes parameters without emitting `valueChanged`, for performance; instead `YQSystemEvent.presetRecalled` / `consoleFileLoaded` trigger a recursive `updateUI()` over the whole Detail tree.
- When the widget's own value changes (for any reason, including being updated from the backend) it calls `param.setValue(...)`. So the backend receives an echo of every value it reports; a reimplementation should not re-send unchanged values or must make the backend tolerate it.

`YQParamID.PARAM_DUMMY` is the "no parameter" placeholder.

### 2.2 `AGSlider` (horizontal value slider)

Qt Quick Controls 2 `Slider` with custom visuals, implicit size 170 x 34.

Properties: `paramID`; `expressionType` (default `YQParameterAccessor.NUMBER`); `balloon` (default false); `disabledDesign` (default false); `handleOperationOnly` (default true); `initializeByDoubleClick` (default false).

Range and value:

```
refresh():                       // on paramID or expressionType change
    from = -inf; to = +inf       // avoid clamping the new value against the old range
    stepSize = 1
    value = param.value(expressionType)
    from  = param.minimum(expressionType)
    to    = param.maximuim(expressionType)
valueUpdate():  value = param.value(expressionType)
onValueChanged: param.setValue(value, expressionType)
```

`snapMode` is the Qt default (no snapping), so dragging produces fractional values between `from` and `to`; rounding/quantising is left to the backend. `stepSize = 1` only affects wheel and keyboard steps. There is no fine-adjust mode.

Appearance:

- Track: 4 px high, radius 2, `#3c3f43`, spanning the slider's available width, vertically centred.
- Fill: from the track's left end, width `visualPosition x trackWidth`, `#cfcfcf` (or `#666666` with `disabledDesign`).
- Handle: 24 x 24 circle, fill `#25282a`, 4 px ring `#ffffff` (or `#666666` with `disabledDesign`); x = `leftPadding + visualPosition x (availableWidth - 24)`. Drop shadow: offset (0, 2), radius 6, `#80000000`. While pressed a `#40000000` circle is drawn over the handle.
- With the Qt Quick Controls "Default" style the slider padding is 6 px, so the track is `width - 12` wide and the handle centre travels `width - 36` px for the full range (style assumption; see Open questions).

Gestures:

| Input | Behaviour |
|---|---|
| Press | A `MouseArea` on top of the slider filters presses. Only a press inside the handle rectangle grown by 8 px on every side is passed to the slider; any other press is swallowed, so clicking the track does nothing. |
| Drag | Standard Qt slider drag: the handle centre follows the pointer 1:1 (absolute position, not relative), value updates live. Qt's slider also moves the handle centre to the pointer at the moment of the press (framework behaviour, not in the QML). |
| Double press (only if `initializeByDoubleClick`) | Home-made detection: the first accepted press starts a 250 ms one-shot timer; a second press on the handle before it fires calls `param.setValue(param.initial())` and is swallowed. |
| Mouse wheel (`wheelEnabled: true`) | Standard Qt behaviour: value changes by `stepSize x angleDelta/120`, i.e. 1 unit of the expression type per wheel notch, wheel up = increase. |
| Up / Down keys (with focus) | `increase()` / `decrease()` (1 unit). Left / Right are the Qt defaults (also 1 unit). |

Value balloon (only when `balloon` is true; used by the overview rows only):

- White rounded rectangle 80 x 40, radius 5, horizontally centred on the handle, its bottom 20 px above the handle top; a white downward triangle 15 wide x 20 high hangs from its bottom centre (overlapping by 1 px). Text: `param.value(YQParameterAccessor.STRING)`, 18 pt bold `#000000`, centred.
- Shown while the slider is pressed. Show animation: `scale` 0→1 in 400 ms `OutBack` together with `opacity` 0→1 in 200 ms `OutCubic`. Hide animation (on release): `opacity` 1→0 in 1000 ms `OutBack`, then made invisible.

### 2.3 `AGPanSlider`

An `AGSlider` with `initializeByDoubleClick: true` and a different track:

- Track 4 px, `#3c3f43`. An 8 x 8 white dot marks the centre.
- Fill (`#cfcfcf`, only drawn when the control is enabled) grows from the centre towards the handle: if `visualPosition <= 0.5` it spans from `(visualPosition) x trackWidth` to the centre, otherwise from the centre to `visualPosition x trackWidth`.
- "L" at the left and "R" at the right, each in an 8 px wide box immediately outside the slider's left/right edge, vertically centred, 12 pt `#6d7178`.

Double-clicking the handle resets pan to `param.initial()`.

### 2.4 `AGSwitch` (on/off)

Qt `Switch` used as a plain button (`checkable: false`), implicit size 42 x 26. State is the custom bool `on`.

- With a real `paramID`: `on = param.value(YQParameterAccessor.BOOL)`; clicking calls `param.setValue(!on)` and waits for the backend's `valueChanged` to flip. With `PARAM_DUMMY`: toggles `on` locally (not used in this scope).
- Track: 42 wide x 18.2 high (70 % of height), vertically centred, fully rounded; `#77c033` when the handle's centre is at or right of the switch's centre, else `#505050`; colour animates over 200 ms `OutQuart`.
- Handle: 26 x 26 white circle with a `#80000000` shadow offset (0, 2). x = 0 when off, 16 when on; x animates over 200 ms `OutQuart`.
- Gestures: click anywhere toggles. The handle can also be dragged horizontally (0..16 px, no drag threshold); on release after a drag, handle centre in the left half sets false, right half sets true.

### 2.5 `AGSegmentedControl` / `AGSegmentedButton`

A row of mutually exclusive buttons generated from a `texts` array; each button is `width / texts.length` wide. `currentSegmentIndex` is the selected index (two-way).

Button drawing (Canvas, line width 1.5, inset 1.5 px from each edge): first button has a semicircular left end (radius `(height - 3)/2`), last button a semicircular right end, others are rectangles. Fill `#000000`. Outline `#ffffff` when selected, `#444444` otherwise. Text 13 pt, `#ffffff` selected, `#888888` otherwise. Pressed: `#40000000` overlay.

Used once: HIGH / LOW in the amp editor (140 x 30, texts `["HIGH", "LOW"]`).

### 2.6 `AGDropdownList` (image-only combo box)

Qt `ComboBox` whose model rows are `{ imageSource, value }` (`valueRole: "value"`); it shows images only.

- Closed: pill, `#303030`, radius height/2; the current row's image (20 x 20, aspect-fit) centred in the area left of the indicator; indicator = 14 x 10 white "V" chevron (line width 2), right margin 10.
- Disabled automatically when it has fewer than 2 rows; then a `#60000000` overlay covers it. Pressed: `#40000000` overlay.
- Popup: directly below (y = height + 1), same width, background `#303030` with the same radius; rows are 1.5 x the control height, image centred; highlighted row `#484848` (top corners rounded on the first row, bottom corners on the last); pressed row `#33000000` overlay. Fade in/out 200 ms.

Used once: EQ band type (80 x 28, rows 42 px high).

### 2.7 `AGDial` (read-only knob)

Qt `Dial`, `snapMode: SnapAlways`, range from the backend: `from = param.minimum()`, `to = param.maximuim()`, `stepSize = param.step()`, `value = param.value()`.

- Face: circle of diameter D = min(width, height), `#52545b`, 1 px border `#f0f0f0`.
- Pointer: 1 px wide line, `#f0f0f0`, length 0.4 D, running from 0.09 D to 0.49 D from the centre, rotated about the centre by the dial angle. Qt's dial angle is `-140° + position x 280°` (0° = straight up).
- If the parameter is binary (`from 0, to 1, step 1`) the angle is multiplied by 0.3, giving -42° for 0 and +42° for 1.

In this scope all three instances are `enabled: false` (display only) inside the AMP SIM thumbnail.

### 2.8 `GraphBand` (draggable graph handle)

Checkable `Button`, 40 x 40 hit box, visual = 24 x 24 circle centred in it: `#cccccc` when checked, `#888888` otherwise. One-character label, 15 pt bold: `#222222` when checked, `#ffffff` otherwise. Each handle has a drop shadow (radius 6, `#a0000000`). While pressed the handle and shadow are scaled to 1.3 (instant, no animation).

### 2.9 `OverviewParameterLayout` (overview row: label + slider + optional switch)

Properties: `title`, `sliderParamID`, `buttonParamID`, `sliderType` (`Normal` | `Pan`), `layoutType` (`OneLine` | `TwoLine`), `sliderDisabledDisign` (sic).

- Contains one `AGSlider` and one `AGPanSlider` (both with `balloon: true`); only the one matching `sliderType` is visible, and only if `sliderParamID !== PARAM_DUMMY`. The `AGSwitch` is visible only if `buttonParamID !== PARAM_DUMMY`.
- One-line (portrait): height 34. Label at the left, vertically centred (13 pt white). Slider spans from x = 70 to width - 70. Switch right-aligned, vertically centred.
- Two-line (landscape): height 52 if the switch is visible, else 48. Label at the top-left; slider at the bottom, spanning x = 11 to width - 11; switch at the slider's left edge + 6, vertically centred on the slider.

Portrait reference: row width 351, slider 211 wide (handle travel ≈175 px).

### 2.10 `DetailParameterLayout` (editor row: label + slider + value read-out)

Properties: `title`, `paramID`, `valueTextVisible`, `enabled` (aliases the slider's `enabled`).

- One-line (portrait): height 34. Label: 80 px wide column at the left (13 pt white, left-aligned). Read-out: 56 px wide column at the right, right-aligned, text = `param.value(YQParameterAccessor.STRING)` (formatting and unit come from the backend). Slider fills the space between them.
- Two-line (landscape, state `"stateTwoLine"`): height 50; label (width 100) top-left, read-out (width 56) top-right, slider full width at the bottom.
- The slider's `expressionType` is `YQParameterAccessor.Index` for these parameters and `YQParameterAccessor.NUMBER` for all others: `PARAM_CH{1,2}_EQBAND{1..4}_q`, `PARAM_CH{1,2}_EQBAND{1..5}_frequency`, `PARAM_Reverb_hpf`, `PARAM_Reverb_lpf`. With `Index` the slider position is linear in the parameter's value-table index, and one wheel notch moves one table entry.
- No balloon. No double-click reset.

Portrait reference: row width 351, slider 215 wide (handle travel ≈179 px).

### 2.11 `LevelMeterUnit` / `GRMeterUnit`

`LevelMeterUnit`: a title (12 px high, bottom-aligned, centred) above an `AGLevelMeter` (8 px wide, centred, fills the height), 5 px apart (default layout spacing). Landscape state: title (26 px wide) and a horizontal meter (8 px high) side by side with right-to-left layout direction.

`GRMeterUnit` (title above an `AGGRMeter`) exists in the source but is not instantiated anywhere.

### 2.12 `CurrentPresetButton` (the "PRESETS" pill)

- Pill: full width x 28, `#505050`, radius 14. Pressed: `#40000000` overlay.
- Icon disc at the left end: circle of diameter 1.4 x height (39.2), same colour, vertically centred (overhangs 5.6 px above and below). Icon inside with 8 px margins, aspect-fit, tinted white.
- Text: current preset title, 13 pt `#ffffff`, vertically centred, left margin = disc width + 8.
- `EditMark` 16 x 16, right margin 8, vertically centred; visible when the corresponding edited flag is true.

`EditMark`: a 1 px white circle outline filling its box with a bold white "E" (font size 0.6 x box height).

### 2.13 Comp editor (`CompEditorLayout`)

Header strip (height 52): "COMP" (15 pt white, left margin 12) and an `AGSwitch` 10 px to its right bound to `PARAM_CHn_COMP_on`.

Body (`GridLayout`, bottom margin `20 + safeBottom`, default 5 px spacing):

1. Graph area: full width; preferred height = body height - parameter list height; maximum height = graph width. Inside it the graph (`CompGraph` with `bandVisible`, `gridVisible`, `indexVisible` all true) has margins left 20, right 20, bottom 12.
   - GR meter (`AGGRMeter`, 8 px wide): left edge 5 px right of the graph, from 1/5 to 4/5 of the graph height; background `#202020`; `meterDataID` = `METER_CH1_CompGR` / `METER_CH2_CompGR`. Caption "GR" (10 pt `#6d7178`) centred above it with a 4 px gap.
2. Parameter list (`ScrollView`, left/right margin 12, clipped; `Column` spacing 3) with five `DetailParameterLayout` rows: THRESH, RATIO, ATTACK, RELEASE, GAIN (182 px of content).
3. Filler.

Portrait reference: graph 335 wide x ≈268 high. The 5 px row spacings are not accounted for in the preferred-height formula, so Qt compresses the graph area and the parameter viewport by about 10 px in total (the parameter list then scrolls by a few px).

Landscape: three columns in one row; the parameter list becomes a 180 px wide column of two-line rows with right padding 12 and bottom padding `20 + safeBottom`.

### 2.14 EQ editor (`EQEditorLayout`)

Header strip (height 52), left to right:

| Element | Position | Binding |
|---|---|---|
| "EQ" | left margin 12 | |
| EQ switch | 10 px right of "EQ" | `PARAM_CHn_EQ_on` |
| "HPF" | its left edge 78 px right of the right edge of "EQ" | |
| HPF switch | 10 px right of "HPF" | `PARAM_CHn_EQ_hpfOn` |
| Type dropdown (`AGDropdownList`, 80 x 28) | 36 px right of the HPF switch | type of the selected band, see below |

Body: same structure as the comp editor. Graph = `EqGraph` with `bandVisible`, `gridVisible`, `indexVisible` true, margins 20/20/12. Parameter rows: Q, FREQ, GAIN (108 px of content). Portrait reference: graph 335 x 323.

The rows and the dropdown always edit the band currently selected in the graph (`currentBandIndex`, 0..4):

| Selected band | Handle label | Q row | FREQ row | GAIN row | Type parameter | Types offered (value) |
|---|---|---|---|---|---|---|
| 0 | "1" | `EQBAND1_q` | `EQBAND1_frequency` | `EQBAND1_gain` | `EQBAND1_type` | Peak/Dip (0), Low Shelf (1) |
| 1 | "2" | `EQBAND2_q` | `EQBAND2_frequency` | `EQBAND2_gain` | `EQBAND2_type` | Peak/Dip (0) only, dropdown disabled |
| 2 | "3" | `EQBAND3_q` | `EQBAND3_frequency` | `EQBAND3_gain` | `EQBAND3_type` | Peak/Dip (0) only, dropdown disabled |
| 3 | "4" | `EQBAND4_q` | `EQBAND4_frequency` | `EQBAND4_gain` | `EQBAND4_type` | Peak/Dip (0), High Shelf (2), Low Pass (4) |
| 4 | "H" | `PARAM_DUMMY` | `EQBAND5_frequency` | `PARAM_DUMMY` | `PARAM_DUMMY` | High Pass (3) only, dropdown disabled |

(All IDs are prefixed `YQParamID.PARAM_CH1_` or `PARAM_CH2_`.)

Type values and their dropdown icons: 0 `qrc:/image/icon_Peak_Dip.svg`, 1 `icon_LowShelf.svg`, 2 `icon_HighShelf.svg`, 3 `icon_HighPass.svg`, 4 `icon_LowPass.svg` (white glyphs, about 11-14 px natural size).

Row visibility by the effective type (band 4/"H" is treated as type 3):

| Type | Q | FREQ | GAIN |
|---|---|---|---|
| 0 Peak/Dip | shown | shown | shown |
| 1 Low Shelf, 2 High Shelf | hidden | shown | shown |
| 3 High Pass, 4 Low Pass | hidden | shown | hidden |

"Hidden" means opacity 0 and slider disabled; the row keeps its space.

Behaviour details:

- Choosing a dropdown row calls `paramCurve.setValue(currentValue)`.
- When the selected band changes, the dropdown model is rebuilt. While rebuilding, the type accessor's `paramID` is temporarily set to `PARAM_DUMMY` so that the transient index change is not written to the device (translated comment), then restored, then `currentIndex = indexOfValue(paramCurve.value())`.
- For band "H" the code intends to force the displayed type to 3 by comparing against `YQEqGraphCalc.Band5HPF`. Every other place in the source uses `YQEqGraphCalc.Band5`. If `Band5HPF` is not a real enum key the comparison is always false and the dropdown would keep showing the previous band's icon while "H" is selected. See Open questions.

### 2.15 Amp editor (`GAmpEditorLayout`, CH 2 only)

Header strip (52): "AMP" + `AGSwitch` on `PARAM_CH2_AmpSimOn`.

Below (top margin 8, left/right margin 12, bottom padding `20 + safeBottom`): a `ScrollView` with a one-column grid; row spacing 6 when the editor is taller than 450 px, else 3.

| Row | Control | Parameter |
|---|---|---|
| "HIGH / LOW" (row height 32, label column 100 wide) | segmented control 140 x 30, 4 px right of the label, segments "HIGH" (index 0), "LOW" (index 1) | `PARAM_Amp_highLow`; `setValue(currentSegmentIndex)`, index = `param.value()` |
| "GAIN" | slider | `PARAM_Amp_gain` |
| "MASTER" | slider | `PARAM_Amp_master` |
| "TREBLE" | slider | `PARAM_Amp_treble` |
| "MIDDLE" | slider | `PARAM_Amp_middle` |
| "BASS" | slider | `PARAM_Amp_bass` |
| "PRESENCE" | slider | `PARAM_Amp_presence` |
| "OUTPUT" | slider | `PARAM_Amp_outputLevel` |

The seven sliders are `DetailParameterLayout` rows with `valueTextVisible: false`: no numeric read-out is shown, but the 56 px read-out column is still reserved.

Landscape: two columns of two-line rows, vertical scrolling enabled.

### 2.16 Reverb editor (`ReverbEditorLayout`)

Header strip (52): "REVERB" only (no switch).

Body, same structure as the comp editor:

1. Graph area: `ReverbGraph` with margins left 40, right 40, bottom 12, framed by a 1 px `#404040` border. Maximum height = graph width. To its right (4 px gap) a 26 px wide meter block from the top of the graph area to the bottom of the graph: "OUT" caption (12 px high, 10 pt `#6d7178`) and two 8 px `AGLevelMeter` bars (`METER_Effect_L`, `METER_Effect_R`) 1 px apart, background `#202020`.
2. Parameter list, six rows:

| Label | Parameter | Slider expression |
|---|---|---|
| "INI.DELAY" | `PARAM_Reverb_initialDelay` | NUMBER |
| "TIME" | `PARAM_Reverb_revTime` | NUMBER |
| "DIFFUSION" | `PARAM_Reverb_diffusion` | NUMBER |
| "HIGH DAMP" | `PARAM_Reverb_highDamp` | NUMBER |
| "HPF" | `PARAM_Reverb_hpf` | Index |
| "LPF" | `PARAM_Reverb_lpf` | Index |

Portrait reference: graph 295 x 283; parameter content 219 px.

### 2.17 Thumbnails

| Thumbnail | Content |
|---|---|
| `CompGraphLayout` | black rectangle; `CompGraph` with grid only (no handle, no axis labels); caption "COMP" (11 pt `#efefef`) centred at the bottom, drawn over the graph |
| `EQGraphLayout` | black rectangle; `EqGraph` with grid only; caption "EQ" |
| `GAmpLayout` | black rectangle; three read-only `AGDial`s in a row bound to `PARAM_Amp_highLow`, `PARAM_Amp_gain`, `PARAM_Amp_master`; caption "AMP SIM" centred at the bottom with bottom margin 5. Margins: top 10 % of height; left, right and between dials 8 % of width. All three dials are drawn at opacity 0.5 when `PARAM_CH2_AmpSimOn` is false, 1.0 when true. |

Thumbnails are live: they redraw when the parameters change.

### 2.18 Complete parameter table

The QML does not contain any range, step, default, unit or taper. It reads them from the backend at run time through `YQParameterAccessor.minimum()`, `.maximuim()`, `.step()`, `.initial()`, `.scaling()` and `.value(STRING)`. The table therefore lists what the QML does reveal; the "default scene" column is the value in `preset/scene_system_00.csv` (and the matching "Default" Detail presets), given as an indication of the factory value in engineering units. Min, max, step, display format and taper must come from the binary analysis.

`n` is 1 or 2. `k` is 1..4.

| UI label | `YQParamID` | Control(s) | Slider expression | What the QML reveals about scale | Preset CSV column | Default scene value |
|---|---|---|---|---|---|---|
| PAN | `PARAM_CHn_pan` | pan slider (overview) | NUMBER | centre-zero slider; double-click resets to `initial()` | `Pan1`, `Pan2` | 0 |
| REV SEND | `PARAM_CHn_fxSend` | slider (overview) | NUMBER | | `FXSend1`, `FXSend2` | 0 |
| REV SEND switch / REVERB switch | `PARAM_CHn_EffectSendOn` | switch (overview) | BOOL | | none in Detail presets (`Effect1.On`, `Effect2.On` in the scene file, presumably) | 0 |
| COMP switch | `PARAM_CHn_COMP_on` | switch | BOOL | changes curve colour | `Comp1.On`, `Comp2.On` | CH1 1, CH2 0 |
| THRESH | `PARAM_CHn_COMP_threshold` | slider; graph handle "T" (drag X, wheel) | NUMBER | graph axis -80..+20 dB; wheel step 1 in units of `value/scaling` | `CompN.Threshold` | -24 |
| RATIO | `PARAM_CHn_COMP_ratio` | slider | NUMBER | graph receives `value/maximum` (0..1) | `CompN.Ratio` | 4 (one preset uses 999.999) |
| ATTACK | `PARAM_CHn_COMP_attack` | slider | NUMBER | not used by the graph | `CompN.Attack` | 27 |
| RELEASE | `PARAM_CHn_COMP_release` | slider | NUMBER | not used by the graph | `CompN.Release` | 123 |
| GAIN (comp) | `PARAM_CHn_COMP_gain` | slider | NUMBER | graph receives `value/scaling`; shifts the handle up by this many dB | `CompN.Gain` | 3.1 |
| EQ switch | `PARAM_CHn_EQ_on` | switch | BOOL | changes curve colour only; the drawn curve is the same on or off | `EQn.On` | CH1 1, CH2 0 |
| HPF switch | `PARAM_CHn_EQ_hpfOn` | switch | BOOL | enables band 5 in the drawn curve | `HPFn.On` | CH1 1, CH2 0 |
| Q | `PARAM_CHn_EQBANDk_q` | slider; pinch on graph | Index | pinch steps by table index | `EQn.{Low,MidLow,MidHigh,High}.Q` | 4, 7, 0.63, 0.7 |
| FREQ | `PARAM_CHn_EQBANDk_frequency` | slider; graph handle drag X | Index | graph axis 20..20000 Hz; graph uses `value/scaling` | `EQn.{...}.Freq` | 106, 710, 2500, 4500 |
| GAIN (EQ) | `PARAM_CHn_EQBANDk_gain` | slider; graph handle drag Y, double-click = 0, wheel | NUMBER | graph axis -20..+20 dB; wheel step 0.1 in units of `value/scaling` | `EQn.{...}.Gain` | -4, -1, 1.5, 0 |
| (type dropdown) | `PARAM_CHn_EQBANDk_type` | image dropdown | raw value | 0 Peak/Dip, 1 Low Shelf, 2 High Shelf, 3 High Pass, 4 Low Pass; offered per band as in 2.14 | `EQn.{...}.Type` | 0 |
| FREQ (band "H") | `PARAM_CHn_EQBAND5_frequency` | slider; graph handle drag X | Index | same axis | `HPFn.Frequency` | 125 |
| AMP switch | `PARAM_CH2_AmpSimOn` | switch | BOOL | dims thumbnail dials when off | `Amp.On` | 0 |
| HIGH / LOW | `PARAM_Amp_highLow` | 2-segment control | raw value | 0 = "HIGH", 1 = "LOW" | `Amp.High` (DSP meaning 1 = High, 0 = Low per `dsp-ampsim.md`; the UI labels are the reverse, see 9.2) | 0 |
| GAIN (amp) | `PARAM_Amp_gain` | slider, no read-out | NUMBER | | `Amp.Gain` | 100 |
| MASTER | `PARAM_Amp_master` | slider, no read-out | NUMBER | | `Amp.Master` | 49 |
| TREBLE | `PARAM_Amp_treble` | slider, no read-out | NUMBER | | `Amp.Treble` | 30 |
| MIDDLE | `PARAM_Amp_middle` | slider, no read-out | NUMBER | | `Amp.Middle` | 80 |
| BASS | `PARAM_Amp_bass` | slider, no read-out | NUMBER | | `Amp.Bass` | 66 |
| PRESENCE | `PARAM_Amp_presence` | slider, no read-out | NUMBER | | `Amp.Presence` | 29 |
| OUTPUT | `PARAM_Amp_outputLevel` | slider, no read-out | NUMBER | | `Amp.OutputLevel` | 42 |
| LEVEL (reverb, overview) | `PARAM_Reverb_DryWet` | slider (overview) | NUMBER | | `Rev.Dry/Wet` | -0.1 |
| INI.DELAY | `PARAM_Reverb_initialDelay` | slider | NUMBER | reverb graph offset uses `(value-min)/(max-min)` | `Rev.InitialDelay` | 15.8 |
| TIME | `PARAM_Reverb_revTime` | slider | NUMBER | reverb graph decay uses `(value-min)/(max-min)` | `Rev.RevTime` | 2.8 |
| DIFFUSION | `PARAM_Reverb_diffusion` | slider | NUMBER | | `Rev.Diffusion` | 10 |
| HIGH DAMP | `PARAM_Reverb_highDamp` | slider | NUMBER | | `Rev.HighDump` | 7 |
| HPF (reverb) | `PARAM_Reverb_hpf` | slider | Index | | `Rev.HPF CUT` | 20 |
| LPF (reverb) | `PARAM_Reverb_lpf` | slider | Index | | `Rev.LPF CUT` | 10000 |

The CSV column mapping (Low/MidLow/MidHigh/High = bands 1..4, HPF = band 5) is an inference from matching type values (Low Shelf only on band 1, High Shelf / Low Pass only on band 4) and is not stated in the QML.

Parameters present in the reverb preset files but with no control in the Detail UI: `Rev.RevDelay`, `Rev.Density`, `Rev.E/R balance`, `Rev.F/B Level`.

Related parameter outside this scope: `LayoutView` owns an accessor on `PARAM_CH1_CompEqOn` and sets it true when the device comes online while Simple mode is showing.

---

## 3. Graphs and meters

### 3.1 EQ graph (`EqGraph`)

Properties: `channel` (1|2), `currentBandIndex` (default `YQEqGraphCalc.Band1`), `bandVisible`, `gridVisible`, `indexVisible` (all default false).

All geometry comes from one `YQEqGraphCalc` instance configured with:

```
freqMin: 20     freqMax: 20000     gainMin: -20     gainMax: 20
canvasWidth:  max(0, graph width)   canvasHeight: max(0, graph height)
on creation:
    setBandOnOff(Band1..Band5, true)
    setBandFilterType(Band5, FilterType_HPF)
    setBandOnOff(BandAll, true)
```

Feeding the calculator (`refresh()`, run on creation, on size change, on channel change, and when EQ-on, HPF-on or any band type changes):

```
for k in 1..4:
    setBandFilterParam(Bandk, Q, qk.value()/qk.scaling())
    setBandFilterParam(Bandk, F, fk.value()/fk.scaling())
    setBandFilterParam(Bandk, G, gk.value()/gk.scaling())
    setBandFilterType (Bandk, map(typek.value()))
setBandOnOff(Band5, hpfOn.value())
setBandFilterParam(Band5, F, f5.value()/f5.scaling())

map: 0 -> FilterType_PEQ, 1 -> FilterType_LShelf12DBOct, 2 -> FilterType_HShelf12DBOct,
     3 -> FilterType_HPF, 4 -> FilterType_LPF  (anything else: assert, FilterType_FilterNone)
```

When a single Q, F or G value changes, only that one `setBandFilterParam(band, type, value()/scaling())` is called, followed by a repaint and handle reposition.

Note: the EQ on/off parameter is never given to the calculator. EQ off only changes colours.

Layers, bottom to top:

1. Wheel `MouseArea` and `PinchArea` (only when `bandVisible`).
2. Grid canvas (only when `gridVisible`).
3. Combined-curve canvas.
4. Selected-band curve canvas (only when `bandVisible`).
5. Frame: 1 px `#444444` border.
6. Five handles and their shadows (only when `bandVisible`).

Grid:

```
for each {pos, label} in calc.xScaleLines([1]):          // argument is the array [1]
    vertical line x = pos, from y 0 to height, 1 px, #30ffffff
    if indexVisible: draw label at (pos, height), align centre, baseline bottom,
                     12px "Noto Sans CJK JP", #a0ffffff
for each {pos, label} in calc.yScaleLines(10):
    horizontal line y = pos, from x 0 to width, 1 px, #30ffffff
    if indexVisible and label is neither "20" nor "-20":
                     draw label at (2, pos), align left, baseline middle, same font/colour
```

Line positions and label strings are produced by the backend. From the arguments the expected result is vertical lines at decades (100, 1 k, 10 k) and horizontal lines every 10 dB with -10, 0, 10 labelled; this is an expectation, not something the QML states.

Combined curve:

```
pts = calc.generateGraphPath(YQEqGraphCalc.BandAll)      // array of {x, y} in canvas px
polyline through pts, width 2, round joins,
    colour #8feb4a if EQ on else #a0d8ffb0
then continue the same path: lineTo(width, height), lineTo(0, height), close, fill
    colour #408feb4a if EQ on else #40d8ffb0
```

Selected-band curve: `calc.generateGraphPath(selectedBand)` as a 1 px `#cccccc` polyline, no fill.

Handles: five `GraphBand`s labelled "1", "2", "3", "4", "H" in an exclusive group; the selected one is drawn on top (`z: 1`). Handle centre positions:

```
x_k = calc.canvasXFromFreq(f_k.value()/f_k.scaling())            k = 1..5
y_k = calc.canvasYFromGain(g_k.value()/g_k.scaling())            k = 1..3
y_4 = calc.canvasYFromGain(0) if band-4 type is Low Pass, else canvasYFromGain(g_4...)
y_5 = height / 2
```

Gestures (only when `bandVisible`, i.e. in the EQ editor):

| Gesture | Behaviour |
|---|---|
| Press a handle | Selects that band (rows and dropdown switch to it), scales the handle to 1.3. Release or cancel restores 1.0. |
| Drag a handle | Relative drag. With (dx, dy) = pointer offset from the press point in the handle's own coordinates: ignored while `abs(dx) < 0.01` or `abs(dy) < 0.01` (source comment: on macOS a plain click reports movement). Otherwise `freq = calc.freqFromCanvasX(handleCentreX + dx)`, capped at 2147483.647, then `paramF.setValue(freq x paramF.scaling())`; and if the band has a gain parameter `gain = calc.gainFromCanvasY(handleCentreY + dy)`, `paramG.setValue(gain x paramG.scaling())`. No clamping to the parameter range is done in the QML; the handle follows whatever value the backend accepts. Band "H" has no gain parameter, so only frequency changes. Band 4 in Low Pass mode still writes its gain parameter when dragged vertically, although its handle stays on the 0 dB line. |
| Double-click a handle | If the band has a gain parameter: `paramG.setValue(0)`. Further movement is ignored until release. |
| Mouse wheel anywhere on the graph | Acts on the selected band's gain (nothing for band "H"). Accumulate `angleDelta.y / 8` (degrees). When the sum reaches +15 or more: gain -= 0.1; when -15 or less: gain += 0.1; then the accumulator resets to 0. Gain here is `value/scaling`; it is clamped to `[minimum/scaling, maximum/scaling]` and written back as `gain x scaling`. So wheel up lowers the gain (subject to the OS scroll-direction setting). |
| Pinch anywhere on the graph | Acts on the selected band's Q (nothing for band "H"). At pinch start remember `firstQ = paramQ.value(Index)`. On each update `q = firstQ - floor((pinch.scale - 1) / 0.05)`, clamped to `[minimum(Index), maximuim(Index)]`, `paramQ.setValue(q, Index)`. |

### 3.2 Compressor graph (`CompGraph`)

Properties: `channel`, `bandVisible`, `gridVisible`, `indexVisible`.

`YQCompGraphCalc` configuration: `inputMin: -80`, `inputMax: 20`, `outputMin: -80`, `outputMax: 20`, `canvasWidth`/`canvasHeight` = graph size.

Feeding the calculator (`refresh()`, run on creation, size change, channel change, and when comp-on, gain, ratio or threshold changes):

```
calc.setCompParam(YQCompGraphCalc.Gain,      gain.value() / gain.scaling())
calc.setCompParam(YQCompGraphCalc.Ratio,     ratio.value() / ratio.maximuim())
calc.setCompParam(YQCompGraphCalc.Threshold, threshold.value())          // raw, not divided by scaling
```

Attack and release accessors are assigned but not used.

Grid: identical drawing code to the EQ grid, with `calc.xScaleLines(20)` and `calc.yScaleLines(20)` (a number, not an array) and with labels `"+20"` and `"-80"` skipped on both axes. X labels sit on the bottom edge, centred on their line; Y labels at x = 2, centred on their line.

Transfer curve:

```
pts = calc.generateGraphPath()                            // array of {x, y}
polyline through pts, width 2, colour #ead650 if comp on else #a0ffffa0
continue path: lineTo(width, height), lineTo(0, height), close, fill
    colour #30ead650 if comp on else #30ffffa0
```

Frame: 1 px `#444444`.

Threshold handle: one `GraphBand` labelled "T", always in the selected look, with a shadow. Its centre is at

```
x = calc.canvasXFromInput(T)            T = threshold.value()/threshold.scaling()
y = calc.canvasYFromOutput(T + G)       G = gain.value()/gain.scaling()
```

i.e. on the knee of the curve after make-up gain.

Gestures (only when `bandVisible`, i.e. in the comp editor):

| Gesture | Behaviour |
|---|---|
| Press | Hit test as coded: pointer x in `[band.x + 10, band.x + 50]` and y in `[band.y + 10, band.y + 50]`, where (band.x, band.y) is the top-left of the handle's 40 x 40 box. (The intent was evidently a 10 px margin around the box, but the written test shifts the area by +10 px.) On a hit: start dragging, scale handle and shadow to 1.3. |
| Drag | Horizontal only, relative: `x = handleCentreXAtPress + (mouseX - mouseXAtPress)`; `input = calc.inputFromCanvasX(x) x threshold.scaling()`, clamped to `[threshold.minimum(), threshold.maximuim()]`; `threshold.setValue(input)`. |
| Release / cancel | Stop dragging, scale back to 1.0. |
| Mouse wheel anywhere on the graph | Same accumulator as the EQ graph (±15°), step 1: +15 or more lowers the threshold by 1, -15 or less raises it by 1 (units of `value/scaling`), clamped, written back as `t x scaling`. |

### 3.3 Gain-reduction meter (`AGGRMeter`)

Implicit size 8 x 70. `meterDataID` selects the meter; `backgroundColor` default `#000000` (`#202020` where used).

```
updateMeter():                      // called every 50 ms
    v = accessor.value()
    if v == cachedValue: return     // cachedValue is an int, initially -1
    cachedValue = v; repaint

paint (width w, height h):
    fill whole rect with #efb254
    v = accessor.value(); min = accessor.minimum(); max = accessor.maximuim()
    if v <= min or v >= max:
        fill whole rect with backgroundColor                      // nothing shown
    else:
        fill rect (0, h - h x (v - min)/(max - min), w, h) with backgroundColor
```

Result: an amber bar hanging from the top whose length is `h x (max - v)/(max - min)`; it is empty at both extremes. No scale marks, no smoothing, no hold in the QML.

### 3.4 Reverb graph (`ReverbGraph`)

A decorative bar picture, black background, redrawn when `PARAM_Reverb_initialDelay` or `PARAM_Reverb_revTime` changes or on `updateUI()`.

```
delayRate = (initialDelay.value() - min) / (max - min)        // 0..1, raw values, default expression
timeRate  = (revTime.value()      - min) / (max - min)        // 0..1

barWidth = 3;  barNum = 12
leftPadding = rightPadding = width / 12
offsetX = (width / 6) x delayRate
contentWidth = width - leftPadding - rightPadding
x = barWidth/2 + leftPadding + offsetX
y = height / 6
firstBarLength = height - y
spacing = (contentWidth - barWidth x barNum) / (barNum - 1)
attenuation = 0.03 + 0.2 x (1 - timeRate)
step = firstBarLength x attenuation

repeat up to 12 times:
    vertical line from (x, y) to (x, height)
    x += barWidth + spacing
    y += step
    if y > height: stop
stroke all lines: width 3, #ffffff
```

So a longer initial delay shifts the bars right by up to a sixth of the width (the last bars can run past the right edge and are clipped), and a longer reverb time makes the bars decay more slowly (12 bars losing 3 % of the first bar's length each at maximum; 5 bars losing 23 % each at minimum).

### 3.5 Level meters (`AGLevelMeter`, shared widget)

Implicit size 8 x 70 (portrait), `backgroundColor` default `#000000`.

Portrait layout: a peak lamp (full width x 4 px) at the top, a 3 px gap, then the bar filling the rest.

```
updateMeter(): same change-detection as the GR meter; repaints lamp and bar

lamp:  #d05848 if value >= maximuim() - 3 else backgroundColor

bar (width w, height h):
    linear gradient from (0, 0) to (w, h)        // effectively top to bottom
        0.0  rgb(208,  88,  72)
        0.1  rgb(239, 235,  94)
        0.5  rgb(156, 213,  70)
        1.0  rgb(113, 191,  57)
    fill whole rect with the gradient
    v = (value <= min) ? 0 : value - min
    cover rect (0, 0, w, h - h x v/(max - min)) with backgroundColor
```

(The source builds the stop colours as `Qt.rgba(r/256, g/256, b/256, 1)`, so each channel is about 0.4 % darker than the listed 8-bit value.)

Result: a bar growing from the bottom, length linear in the raw meter value between the accessor's minimum and maximum. There is no dB scale, no tick marks, no numeric read-out, no ballistics and no peak hold in the QML: the lamp is lit only while the current sample is within 3 raw units of the maximum. Any smoothing or hold would have to be in the backend's meter data.

Landscape variant (only used by the editor tab strip in landscape): bar on the left growing left to right, lamp (4 px wide) at the right end, gradient reversed so that red is at the right.

Refresh rate: one `Timer` in `LayoutView` (50 ms, repeating, always running, in both modes) calls `updateMeter()` on every meter of the Detail tree, visible or not: CH 1/CH 2 overview IN/OUT, overview reverb L/R, both channel editors' IN/OUT and GR, reverb editor L/R.

Meter IDs used: `YQMeterID.METER_CH1_Input`, `METER_CH2_Input`, `METER_CH1_Output`, `METER_CH2_Output`, `METER_CH1_CompGR`, `METER_CH2_CompGR`, `METER_Effect_L`, `METER_Effect_R`.

---

## 4. Preset list

### 4.1 The popup

| | Channel editor | Reverb editor |
|---|---|---|
| Type | Qt Quick Controls `Popup`, parented to the window overlay, non-modal, `dim: true` | same |
| Dim layer | `#60000000` over the whole window | same |
| Background | `#60646A` | `#60646A` |
| Portrait geometry | full width, height `110 + safeBottom`, slides to the bottom edge of the window (y 610..720) | full width, height `100 + safeBottom` (y 620..720) |
| Landscape geometry | docked to the right edge, width `110 + safeRight`, full height | width `100 + safeRight` |

It overlaps the lower part of the editor (the parameter rows) while open.

### 4.2 The list (`PresetListView`)

A `ListView`, horizontal in portrait (vertical in landscape), `spacing: 2`, clipped. Portrait: 16 px above and below the list inside the popup; 16 px content margins at the left and right ends. Thin scroll bars (`AGScrollBar`: 4 px thumb `#a0a0a0`, rounded, shown only when the content is larger than the view). At both ends a 16 px gradient from `#60646A` to transparent hints that the list scrolls.

Tile (delegate): square, side = `min(list.height, list.width) - scrollBarHeight - 2`. Portrait reference: ≈68 px for channels, ≈58 px for reverb (assuming the default-style scroll bar height of 8).

| Tile part | Normal | Selected (`ListView.currentIndex === index`) |
|---|---|---|
| Border | 1 px `#51545A` | 2 px `#ffffff` |
| Fill | transparent | `#26ffffff` |
| Upper title (`upperTitle`), top margin 4, centred, 11 pt | `#000000` | `#ffffff` |
| Icon, between the upper title and the bottom bar (2 px above the bar), aspect-fit, tinted with the upper title's colour | black | white |
| Bottom bar, height 14, full width | `#51545A` | `#ffffff` |
| Lower title (`lowerTitle`), centred in the bar, 11 pt | `#000000` | `#000000` |
| Pressed | `#30000000` overlay | same |

### 4.3 Populating (`refresh()`)

Runs when: the list is created, `presetType` changes, `ConnectionWatcher.online` changes, or any of `connectedAG01` / `connectedAG03` / `connectedAG06` changes.

```
presetList.dataType = Ch1DetailModePreset | Ch2DetailModePreset | ReverbDetailModePreset   (by presetType)
presetList.modelID  = AG01     if ConnectionWatcher.connectedAG01
                      AG03MK2  else if connectedAG03
                      AG06MK2  else if connectedAG06
                      AG01     otherwise
model.clear()
for element in presetList.elements:
    icon = DetailModePresetData.channelImageSource(element.category)     // channel lists
         | DetailModePresetData.reverbImageSource(element.category)      // reverb list
    model.append({ upperTitle: element.upperTitle, lowerTitle: element.lowerTitle, iconSource: icon })
currentIndex = 0
DetailModePresetData.{channel1|channel2|reverb}.currentPresetIndex = 0
```

Important consequence: every refresh (for example every connect/disconnect) resets the highlighted tile and the displayed "current preset" to index 0 without recalling anything.

### 4.4 Selecting

```
on tile click (index):
    listView.currentIndex = index
    presetList.recall(index)
    DetailModePresetData.{channel1|channel2|reverb}.currentPresetIndex = index
```

`index` is the position in the filtered list (`presetList.elements`), not a file number. The popup stays open. After the recall the backend is expected to emit `YQSystemEvent.presetRecalled`, on which `LayoutView` calls `DetailOverview.updateUI()` (only while Detail mode is showing) to refresh every control and graph.

The current preset shown on the overview and on the pill is always `DetailModePresetData.<target>.currentPresetTitle` and `.currentPresetImageSource`, which follow `currentPresetIndex`. Besides the list, one other place writes it: Simple mode's `recallPreset()` sets `DetailModePresetData.channel1.currentPresetIndex` to the Detail CH 1 preset equivalent to the chosen Simple combination (index table in `view/simple/SimpleModeView.qml`: AG01 indices 0..5 = High/Middle/Low x Speech/Sing with condenser; other models 0..17 = High/Middle/Low x Dynamic/Condenser/Headset x Speech/Sing).

### 4.5 The "edited" mark

Shown as an encircled "E" next to the preset name on the overview (12 px) and inside the pill (16 px). Visibility is bound to `PresetList.ch1Edited`, `PresetList.ch2Edited`, `PresetList.reverbEdited`. Each place creates its own throw-away `PresetList { dataType: PresetList.Ch1DetailModePreset }` just to read these flags (translated comment: the edit flag cannot be read unless some dataType is set), so the flags behave as global state, independent of the instance's `dataType`. When they turn on and off is decided by the backend.

### 4.6 Storing, naming, limits

There is no UI in Detail mode (or anywhere in the extracted QML) to store, rename or delete Detail presets. `presetList.recall(index)` is the only `PresetList` method called. For cross-reference: the binary's symbol table has `PresetList::store(int const&, QString const&)`, the string table has user-library name patterns (`ch1_detail_lib_user_%02d`, `ch2_detail_lib_user_%02d`, `rev_detail_lib_user_%02d`), and an unused icon `icon_user_navy.svg` exists, so user presets appear to be a backend capability that this UI version does not expose.

### 4.7 Categories and icons

The QML passes `element.category` to `DetailModePresetData.channelImageSource()` / `.reverbImageSource()` and uses the returned URL. The mapping itself is in the backend. The binary's string table lists the icon URLs in this order, which matches the category numbers found in the CSV files:

| Channel category | Icon | Used by presets |
|---|---|---|
| 0 | `qrc:/image/icon_ch_default_navy.svg` | Default |
| 1 | `qrc:/image/icon_dynamic_navy.svg` | ".../Dynamic" |
| 2 | `qrc:/image/icon_condencer_navy.svg` | ".../Condenser" |
| 3 | `qrc:/image/icon_headset_navy.svg` | ".../Headset" |
| 4 | `qrc:/image/icon_EG_navy.svg` | E. Guitar |
| 5 | `qrc:/image/icon_AG_navy.svg` | A. Guitar |
| 6 | `qrc:/image/icon_EB_navy.svg` | E. Bass |
| 7 (presumed) | `qrc:/image/icon_user_navy.svg` | none shipped |

| Reverb category | Icon | Preset |
|---|---|---|
| 0 | `qrc:/image/icon_rev_default_navy.svg` | Default |
| 1 | `qrc:/image/icon_hall_navy.svg` | Hall |
| 2 | `qrc:/image/icon_stage_navy.svg` | Stage |
| 3 | `qrc:/image/icon_room_navy.svg` | Room |

The icons are single-colour (`#181A1E`) SVGs; the UI always recolours them (white on the overview, pill and selected tile; black on unselected tiles).

### 4.8 Shipped system presets

File format: two lines. Line 1 starts with `;` and is a comma-separated header; line 2 holds the values. The first column is `Name`, the last two are `Category` and `ModelBitmap`. Files do not all have the same columns (a preset only carries the parameters it sets):

| Header variant | Files |
|---|---|
| CH1 full (30 columns, includes `FXSend1`, `Pan1`) | ch1 00..17, 20 |
| CH1 without `FXSend1`/`Pan1` (28) | ch1 18, 19 |
| CH2 with full amp block `Amp.On, Amp.High, Amp.Gain, Amp.Master, Amp.Treble, Amp.Middle, Amp.Bass, Amp.Presence, Amp.OutputLevel` (37) | ch2 00..02 |
| CH2 without `EQ2.High.Q`, with `Amp.On` only (28) | ch2 03, 04 |
| CH2 with `Amp.On` only (29) | ch2 05, 06, 25 |
| CH2 with `FXSend2`, `Pan2` and `Amp.On` (31) | ch2 07..24 |
| Reverb (14): `Name, Rev.RevTime, Rev.Diffusion, Rev.HPF CUT, Rev.LPF CUT, Rev.RevDelay, Rev.Density, Rev.E/R balance, Rev.InitialDelay, Rev.HighDump, Rev.F/B Level, Rev.Dry/Wet, Category, ModelBitmap` | rev 00..03 |

CH 1 library (`ch1_detail_lib_system_NN.csv`):

| NN | Name | Category | ModelBitmap |
|---|---|---|---|
| 00 | Voice High/Speech/Dynamic | 1 | 30 |
| 01 | Voice High/Sing/Dynamic | 1 | 30 |
| 02 | Voice High/Speech/Condenser | 2 | 31 |
| 03 | Voice High/Sing/Condenser | 2 | 31 |
| 04 | Voice High/Speech/Headset | 3 | 30 |
| 05 | Voice High/Sing/Headset | 3 | 30 |
| 06 | Voice Middle/Speech/Dynamic | 1 | 30 |
| 07 | Voice Middle/Sing/Dynamic | 1 | 30 |
| 08 | Voice Middle/Speech/Condenser | 2 | 31 |
| 09 | Voice Middle/Sing/Condenser | 2 | 31 |
| 10 | Voice Middle/Speech/Headset | 3 | 30 |
| 11 | Voice Middle/Sing/Headset | 3 | 30 |
| 12 | Voice Low/Speech/Dynamic | 1 | 30 |
| 13 | Voice Low/Sing/Dynamic | 1 | 30 |
| 14 | Voice Low/Speech/Condenser | 2 | 31 |
| 15 | Voice Low/Sing/Condenser | 2 | 31 |
| 16 | Voice Low/Speech/Headset | 3 | 30 |
| 17 | Voice Low/Sing/Headset | 3 | 30 |
| 18 | Acoustic/Instruments/Dynamic | 1 | 30 |
| 19 | Acoustic/Instruments/Condenser | 2 | 30 |
| 20 | Default | 0 | 31 |

CH 2 library (`ch2_detail_lib_system_NN.csv`):

| NN | Name | Category | ModelBitmap |
|---|---|---|---|
| 00 | E. Guitar/Clean | 4 | 30 |
| 01 | E. Guitar/Crunch | 4 | 30 |
| 02 | E. Guitar/Distortion | 4 | 30 |
| 03 | A. Guitar | 5 | 30 |
| 04 | E. Bass: (trailing colon is in the file) | 6 | 30 |
| 05 | Acoustic/Instruments/Dynamic | 1 | 20 |
| 06 | Acoustic/Instruments/Condenser | 2 | 20 |
| 07..12 | Voice High/{Speech,Sing}/{Dynamic,Condenser,Headset} (same order as CH 1 00..05) | 1,1,2,2,3,3 | 20 |
| 13..18 | Voice Middle/... | 1,1,2,2,3,3 | 20 |
| 19..24 | Voice Low/... | 1,1,2,2,3,3 | 20 |
| 25 | Default | 0 | 30 |

Reverb library (`rev_detail_lib_system_NN.csv`):

| NN | Name | Category | ModelBitmap | RevTime | Diffusion | HPF | LPF | RevDelay | Density | E/R | InitialDelay | HighDump | F/B | Dry/Wet |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 00 | Default | 0 | 31 | 2.8 | 10 | 20 | 10000 | 3.2 | 4 | 99 | 15.8 | 7 | 64 | -0.1 |
| 01 | Hall | 1 | 31 | 3.2 | 8 | 20 | 6700 | 2 | 4 | 56 | 36 | 7 | 64 | -0.1 |
| 02 | Room | 3 | 31 | 1 | 8 | 85 | 8000 | 6 | 4 | 64 | 15 | 7 | 64 | -0.1 |
| 03 | Stage | 2 | 31 | 1.8 | 6 | 20 | 10600 | 12.8 | 4 | 50 | 46 | 7 | 64 | -0.1 |

Channel preset values are in the CSV files themselves (one row each); they are not repeated here.

### 4.9 Per-model filtering (`ModelBitmap`)

The QML only sets `presetList.modelID`; the filtering happens in the backend. What can be inferred from the data:

- Bitmap values in use: 31 (`0b11111`), 30 (`0b11110`), 20 (`0b10100`).
- Bit 0 is the AG01: the Simple-mode index table states that with an AG01 the Detail CH 1 list starts with the six condenser voice presets (indices 0..5), and exactly the bitmap-31 presets are the condenser ones plus Default. Expected AG01 CH 1 list: files 02, 03, 08, 09, 14, 15, 20 (7 tiles).
- For other models the Simple-mode table states CH 1 indices 0..17 are files 00..17 in order, so the list is all 21 files in file order.
- CH 2: bitmap 30 presets (guitars, bass, Default) are for every non-AG01 model; bitmap 20 presets (voice and acoustic-instrument presets) are for the two models on bits 2 and 4. Since only the AG06-type mixers have a microphone input on channel 2, bits 2 and 4 are presumably the AG06 and AG06MK2 and bits 1 and 3 the AG03 and AG03MK2. Confirmed by the binary analysis: bit value 1 AG01, 2 AG03MK2, 4 AG06MK2, 8 AG03, 16 AG06 (see `presets-and-scenes.md` sections 4.7 and 5).
- Reverb presets (31) are for all models.

---

## 5. Animations and timing

| What | Property | Duration | Easing |
|---|---|---|---|
| Simple ↔ Detail cross-fade | opacity of both views | 200 ms | linear |
| Navigation bar colour change on mode switch | colours | 100 ms | linear |
| Editor (`DetailPopup`) open / close | content `y`: height ↔ 0 | 300 ms | `OutQuad` |
| Auto-open of preset popup after entering via a preset strip | delay | 200 ms after the open call | timer |
| Preset popup open (portrait) | `y`: window height → window height - popup height | 200 ms | `OutQuad` |
| Preset popup close (portrait) | `y` → window height | 200 ms | `OutQuad` |
| Preset popup open/close (landscape) | `x`: window width ↔ window width - popup width | 200 ms | `OutQuad` |
| Reverb preset popup, additionally | opacity 0 ↔ 1 | 200 ms | linear |
| EQ type dropdown popup | opacity 0 ↔ 1 | 200 ms | linear |
| Switch handle | `x` | 200 ms | `OutQuart` |
| Switch track colour | colour and border colour | 200 ms | `OutQuart` |
| Slider balloon show | scale 0→1; opacity 0→1 | 400 ms; 200 ms | `OutBack`; `OutCubic` |
| Slider balloon hide | opacity 1→0 | 1000 ms | `OutBack` |
| Graph handle press | scale 1.0 ↔ 1.3 | instant | none |
| Tab switch in channel editor | opacity 1/0 | instant | none |
| Pressed feedback (thumbnails, tabs, preset strip) | opacity 0.6 | instant | none |
| Close button pressed | opacity 0.3 | instant | none |
| Meter polling | | every 50 ms | |
| Pan double-click window | | 250 ms | |
| Graph wheel step | | one step per 15° of accumulated wheel rotation | |

---

## 6. Offline/online behaviour, alerts, analytics

### 6.1 Offline / online

- Nothing in the Detail-mode QML is disabled or hidden when offline. All controls keep working against the backend's parameter store ("DEMO" mode; the navigation bar shows a DEMO badge and lets the user pick the model, which calls `ConnectionWatcher.setDemoModelName`).
- A change of `ConnectionWatcher.online` or of the connected model re-populates all three preset lists and resets their selection and the displayed current preset to index 0 (4.3). No recall is issued by the QML at that moment.
- `ConnectionWatcher.connectedAG01` hides CH 2 and closes its editor (1.7).
- Bulk parameter changes (preset recall, console-file load) do not arrive as `valueChanged`; they arrive as `YQSystemEvent.presetRecalled` / `consoleFileLoaded`, and the Detail tree is refreshed through `updateUI()`. `presetRecalled` refreshes the Detail tree only while Detail mode is showing; entering Detail mode always refreshes it. `consoleFileLoaded` refreshes both trees and forces Detail mode.
- When the device comes online while Simple mode is showing, `LayoutView` sets `PARAM_CH1_CompEqOn` to true (outside this scope).

### 6.2 Alerts

No file in `view/detail/**` opens an alert. Alerts around Detail mode, raised elsewhere:

| Where | Trigger | Text |
|---|---|---|
| `NavigationBar` | pressing "Simple" while in Detail mode | title `qsTr("The Preset setting value changes. Are you sure?")`, buttons `qsTr("Cancel")` / `qsTr("OK")` |
| `main.qml` | closing the window while online | `qsTr("Are you sure you want to exit?")`, `qsTr("The setting value will remain in the AG.")`, Cancel / `qsTr("Quit")`, checkbox `qsTr("Don't show again.")` |
| `main.qml` | `YQDeviceList.onHashMismatched` | `qsTr("title front") + shortModelName + qsTr("title back")`, `qsTr("Application must overwrite the configuration.")`, OK |

### 6.3 Analytics

No file in `view/detail/**` calls `FirebaseAnalyticsService`. Opening editors, changing parameters and recalling presets send nothing from QML. The only Detail-related events are sent by `main.qml`:

| Call | When |
|---|---|
| `FirebaseAnalyticsService.sendScreenViewEvent(!layoutView.detailMode, AGScreen.orientation === AGScreen.Portrait)` | when `detailMode` changes (if `AGScreen.ready`), when orientation changes (if ready), when `AGScreen.ready` changes, and after the first-launch EULA is accepted. First argument true = Simple screen, false = Detail screen. |
| `FirebaseAnalyticsService.sendDeviceConnectedEvent(ConnectionWatcher.deviceModelName, ConnectionWatcher.firmwareVersion)` | when the device goes online (and at start-up / after EULA if already online) |
| `FirebaseAnalyticsService.initialize()` | at start-up if the first-launch flag is already set, otherwise when the EULA is accepted |

---

## 7. Appendix: backend interface used by this section

Imports: `com.yamaha.yqframework 1.0` and `com.yamaha.ag2nd 1.0`. The QML does not show which module provides which name.

### 7.1 `YQParameterAccessor` (instantiable QML type)

| Member | Kind | Arguments used | Inferred meaning |
|---|---|---|---|
| `paramID` | property (rw) | a `YQParamID` value | which parameter this accessor reads and writes; has a change signal (`onParamIDChanged` handlers exist) |
| `valueChanged` | signal | none | the parameter changed individually (not emitted for bulk loads) |
| `value()` | method | none | current value in the default expression; code divides it by `scaling()` to get engineering units, so presumably the raw scaled integer. For on/off and type parameters used directly as bool / 0..4. |
| `value(type)` | method | `YQParameterAccessor.NUMBER`, `.STRING`, `.BOOL`, `.Index` | value as number / display string / bool / value-table index |
| `minimum()`, `minimum(type)` | method | none; `expressionType` (NUMBER or Index); `Index` | lower bound in that expression |
| `maximuim()`, `maximuim(type)` (sic) | method | same | upper bound in that expression |
| `step()` | method | none | step size (used only by `AGDial`) |
| `scaling()` | method | none | divisor between raw value and engineering units (Hz, dB) |
| `initial()` | method | none | default value (used by pan double-click) |
| `setValue(v)` | method | number or bool | write in the default expression; called with fractional numbers during drags |
| `setValue(v, type)` | method | `expressionType` (NUMBER or Index); `Index` | write in the given expression |
| `NUMBER`, `STRING`, `BOOL`, `Index` | enum values | | expression types (spelt exactly so) |

### 7.2 `YQParamID` (enum namespace)

`PARAM_DUMMY`

Per channel (`CH1` and `CH2` variants of each): `PARAM_CHn_pan`, `PARAM_CHn_fxSend`, `PARAM_CHn_EffectSendOn`, `PARAM_CHn_COMP_on`, `PARAM_CHn_COMP_gain`, `PARAM_CHn_COMP_ratio`, `PARAM_CHn_COMP_threshold`, `PARAM_CHn_COMP_attack`, `PARAM_CHn_COMP_release`, `PARAM_CHn_EQ_on`, `PARAM_CHn_EQ_hpfOn`, `PARAM_CHn_EQBAND1_q`, `PARAM_CHn_EQBAND1_frequency`, `PARAM_CHn_EQBAND1_gain`, `PARAM_CHn_EQBAND1_type`, the same four for `EQBAND2`, `EQBAND3`, `EQBAND4`, and `PARAM_CHn_EQBAND5_frequency`.

Channel 2 only: `PARAM_CH2_AmpSimOn`.

Amp: `PARAM_Amp_highLow`, `PARAM_Amp_gain`, `PARAM_Amp_master`, `PARAM_Amp_treble`, `PARAM_Amp_middle`, `PARAM_Amp_bass`, `PARAM_Amp_presence`, `PARAM_Amp_outputLevel`.

Reverb: `PARAM_Reverb_DryWet`, `PARAM_Reverb_initialDelay`, `PARAM_Reverb_revTime`, `PARAM_Reverb_diffusion`, `PARAM_Reverb_highDamp`, `PARAM_Reverb_hpf`, `PARAM_Reverb_lpf`.

In `LayoutView` (context): `PARAM_CH1_CompEqOn`.

### 7.3 `YQMeterDataAccessor` (instantiable) and `YQMeterID` (enum)

| Member | Kind | Inferred meaning |
|---|---|---|
| `meterDataID` | property (rw) | a `YQMeterID` value |
| `value()` | method | current meter reading (polled; compared against an int cache) |
| `minimum()`, `maximuim()` (sic) | methods | reading range |

`YQMeterID` values used: `METER_CH1_Input`, `METER_CH2_Input`, `METER_CH1_Output`, `METER_CH2_Output`, `METER_CH1_CompGR`, `METER_CH2_CompGR`, `METER_Effect_L`, `METER_Effect_R`.

### 7.4 `YQEqGraphCalc` (instantiable; C++ class `YQEQGraphCalc` per the symbol table)

| Member | Kind | Arguments used | Inferred meaning |
|---|---|---|---|
| `freqMin`, `freqMax` | properties | 20, 20000 | X axis range in Hz (presumably logarithmic) |
| `gainMin`, `gainMax` | properties | -20, 20 | Y axis range in dB |
| `canvasWidth`, `canvasHeight` | properties | graph size in px | drawing area |
| `setBandOnOff(band, on)` | method | `Band1`..`Band5`, `BandAll`; bool (also `hpfOn.value()`) | include/exclude a band in the response |
| `setBandFilterType(band, type)` | method | band; a `FilterType_*` value | filter shape |
| `setBandFilterParam(band, param, value)` | method | band; `Q` / `F` / `G`; number in engineering units | filter parameter |
| `generateGraphPath(band)` | method | `BandAll` or a single band | array of `{x, y}` canvas points of the magnitude response |
| `xScaleLines(arg)` | method | `[1]` | array of `{pos, label}` for vertical grid lines (C++ signature has three more bools, defaulted) |
| `yScaleLines(arg)` | method | `10` | array of `{pos, label}` for horizontal grid lines |
| `canvasXFromFreq(f)`, `canvasYFromGain(g)` | methods | Hz, dB | value → pixel |
| `freqFromCanvasX(x)`, `gainFromCanvasY(y)` | methods | px | pixel → value |
| `Band1`, `Band2`, `Band3`, `Band4`, `Band5`, `BandAll` | enum | | `Band1`..`Band5` are compared with the integers 0..4 in the QML, so they equal 0..4 |
| `Band5HPF` | enum? | used once in `EQEditorLayout` | existence unverified (see Open questions) |
| `Q`, `F`, `G` | enum | | parameter kinds |
| `FilterType_FilterNone`, `FilterType_PEQ`, `FilterType_LShelf12DBOct`, `FilterType_HShelf12DBOct`, `FilterType_HPF`, `FilterType_LPF` | enum | | filter shapes |

### 7.5 `YQCompGraphCalc` (instantiable)

| Member | Kind | Arguments used | Inferred meaning |
|---|---|---|---|
| `inputMin`, `inputMax`, `outputMin`, `outputMax` | properties | -80, 20, -80, 20 | axis ranges in dB |
| `canvasWidth`, `canvasHeight` | properties | graph size | drawing area |
| `setCompParam(param, value)` | method | `Gain`: dB; `Ratio`: value/maximum (0..1); `Threshold`: raw value | compressor settings for the curve |
| `generateGraphPath()` | method | none | array of `{x, y}` canvas points of the static transfer curve |
| `xScaleLines(arg)`, `yScaleLines(arg)` | methods | `20` | arrays of `{pos, label}`; labels include `"+20"` and `"-80"` (these two are skipped by the QML) |
| `canvasXFromInput(dB)`, `canvasYFromOutput(dB)`, `inputFromCanvasX(x)` | methods | | value ↔ pixel (`outputFromCanvasY` exists in C++ but is not used) |
| `Gain`, `Ratio`, `Threshold` | enum | | parameter kinds |

### 7.6 `PresetList` (instantiable) and `PresetElement`

| Member | Kind | Values used | Inferred meaning |
|---|---|---|---|
| `dataType` | property (rw) | `PresetList.Ch1DetailModePreset`, `PresetList.Ch2DetailModePreset`, `PresetList.ReverbDetailModePreset` | which library to list |
| `modelID` | property (rw) | `PresetList.AG01`, `PresetList.AG03MK2`, `PresetList.AG06MK2` | model filter (applied against `ModelBitmap`) |
| `elements` | property (list) | iterated with `for...of` | the filtered presets, in order |
| `recall(index)` | method | index into `elements` | load that preset into the device/parameter store |
| `ch1Edited`, `ch2Edited`, `reverbEdited` | properties (bool, notifying) | | current settings differ from the last recalled preset (presumed) |

`PresetElement` properties read: `upperTitle`, `lowerTitle`, `category`. (The C++ class also has `labelName` and `uid`, unused here.)

### 7.7 `DetailModePresetData` (singleton / context object)

| Member | Kind | Inferred meaning |
|---|---|---|
| `channel1`, `channel2`, `reverb` | sub-objects | per-target current-preset state |
| `<target>.currentPresetIndex` | property (written by QML) | index into the filtered list |
| `<target>.currentPresetTitle` | property (read) | display name of the current preset |
| `<target>.currentPresetImageSource` | property (read) | icon URL of the current preset; may be an empty string (the overview hides the icon bump then) |
| `channelImageSource(category)` | method | icon URL for a channel preset category |
| `reverbImageSource(category)` | method | icon URL for a reverb preset category |

### 7.8 `ConnectionWatcher` (singleton / context object)

| Member | Kind | Used for |
|---|---|---|
| `online` | property + `onOnlineChanged` | preset list refresh (also DEMO badge, analytics, close confirmation elsewhere) |
| `connectedAG01`, `connectedAG03`, `connectedAG06` | properties + change signals | CH 2 visibility, preset model filter |
| `deviceModelName`, `firmwareVersion`, `setDemoModelName(name)` | used in `main.qml` / `NavigationBar` only | |

### 7.9 `AGScreen` (singleton / context object)

| Member | Kind | Used for |
|---|---|---|
| `orientation` | property | compared with `AGScreen.Portrait` / `AGScreen.Landscape` for every layout switch |
| `safeAreaTopMargin`, `safeAreaBottomMargin`, `safeAreaLeftMargin`, `safeAreaRightMargin` | properties | margins |
| `optimizePointSize(pointSize, baseDpi)` | method | called with `baseDpi = 72` by every styled text |
| `ready`, `window` | used in `main.qml` / `LayoutView` only | |

### 7.10 Others touching Detail mode from outside this scope

| Name | Member | Use |
|---|---|---|
| `YQSystemEvent` (instantiable, in `LayoutView`) | signals `presetRecalled`, `consoleFileLoaded` | trigger `updateUI()` |
| `FirebaseAnalyticsService` | `initialize()`, `sendScreenViewEvent(bool isSimple, bool isPortrait)`, `sendDeviceConnectedEvent(model, firmware)` | section 6.3 |
| `QML_DEBUG` | context property (bool) | window size |
| `AGProductInfo` | not referenced in this scope (used by the navigation bar and `main.qml`) | |

---

## 8. User-visible strings in this scope

None of the Detail-mode files uses `qsTr`. Every string is a plain literal and is therefore the same in all three shipped languages (the translation files contain no context for any Detail-mode file).

| String | Where |
|---|---|
| `" CH 1 "`, `" CH 2 "` (with surrounding spaces) | overview section titles (`" CH " + channel + " "`), channel editor title |
| `" Reverb "` (with spaces) | overview section title |
| `"Reverb"` | reverb editor title |
| `"IN"`, `"OUT"` | meter captions |
| `"GR"` | gain-reduction meter caption |
| `"PAN"`, `"REV SEND"`, `"REVERB"` | channel overview rows ("REVERB" row only in landscape) |
| `"LEVEL"` | reverb overview row |
| `"L"`, `"R"` | pan slider ends |
| `"COMP"`, `"EQ"`, `"AMP SIM"` | thumbnail captions |
| `"PRESETS"` | editor header |
| `"COMP"` | comp editor header |
| `"THRESH"`, `"RATIO"`, `"ATTACK"`, `"RELEASE"`, `"GAIN"` | comp rows |
| `"T"` | comp graph handle |
| `"EQ"`, `"HPF"` | EQ editor header |
| `"Q"`, `"FREQ"`, `"GAIN"` | EQ rows |
| `"1"`, `"2"`, `"3"`, `"4"`, `"H"` | EQ graph handles |
| `"AMP"` | amp editor header |
| `"HIGH / LOW"`, `"HIGH"`, `"LOW"` | amp row and its segments |
| `"GAIN"`, `"MASTER"`, `"TREBLE"`, `"MIDDLE"`, `"BASS"`, `"PRESENCE"`, `"OUTPUT"` | amp rows |
| `"REVERB"` | reverb editor header |
| `"INI.DELAY"`, `"TIME"`, `"DIFFUSION"`, `"HIGH DAMP"`, `"HPF"`, `"LPF"` | reverb rows |
| `"E"` | edit mark |

Strings supplied by the backend at run time: value read-outs and balloons (`value(STRING)`), graph axis labels (`xScaleLines` / `yScaleLines` `label`), preset titles (`upperTitle`, `lowerTitle`, `currentPresetTitle`).

Translatable strings near this scope (owned by other sections): `"The Preset setting value changes. Are you sure?"` (NavigationBar), `"OK"`, `"Cancel"` (AGAlert). The mode-button captions `"Detail"` / `"Simple"` and the `"DEMO"` badge are literals.

---

## 9. Open questions

### 9.1 Answered by the backend parts (cross-references)

| Topic raised by the QML | Where it is answered |
|---|---|
| Parameter IDs, min / max / step / default, scaling, expression classes, value tables behind `Index`, display strings (everything missing from table 2.18) | `parameter-model.md` sections 1.2, 1.4, 3.3-3.6 |
| `YQParameterAccessor`: `value()` defaults to `NUMBER`; `setValue` converts with `QVariant::toInt()` (rounds a fractional slider value to nearest); `PARAM_DUMMY.value()` is 0; write path and clamping | `parameter-model.md` sections 2.2, 2.3, 3.1 |
| EQ band interdependent limits applied when a handle or slider is moved | `parameter-model.md` section 2.4, `dsp-eq-hpf.md` section 6 |
| Compressor threshold / ratio / gain interlock and the curve maths behind `YQCompGraphCalc` (`CompCalc2`) | `dsp-comp-levels.md` sections 3 and 7, `parameter-model.md` sections 2.5, 3.6 |
| Meter value range: raw 7-bit device byte; display window 36..127 for level meters, 48..108 for GR meters; no change signal (polled) | `parameter-model.md` sections 1.3, 3.2 |
| `upperTitle` / `lowerTitle` = first / second part of `Name` split on "/", third part dropped; `currentPresetTitle` = "upper / lower" | `presets-and-scenes.md` sections 4.8, 4.9 |
| `ModelBitmap` bits: 1 AG01, 2 AG03MK2, 4 AG06MK2, 8 AG03, 16 AG06 (confirms the hypothesis in 4.9); per-model preset lists | `presets-and-scenes.md` sections 4.7, 5 |
| Category to icon tables (channel 0..7, reverb 0..4, both ending in `User`) | `presets-and-scenes.md` section 4.9 |
| When the edited flags turn on (any write to a key of that library) and off (library load) | `parameter-model.md` section 2.3, `presets-and-scenes.md` sections 4.5, 4.8 |
| `PresetList.recall` leads to `YQSystemEvent.presetRecalled` (`onLibraryLoaded`) | `app-services.md` (YQSystemEvent), `presets-and-scenes.md` section 4.8 |
| `PresetList.store` and user libraries (exist in the backend, not reachable from this UI) | `presets-and-scenes.md` sections 4.5, 4.8 |
| `PARAM_Amp_highLow` = CSV key `Amp.High`, on/off 0..1 | `parameter-model.md` section 1.2 (id 67), `dsp-ampsim.md` |
| `PARAM_CHn_EffectSendOn` (`Effect1.On` / `Effect2.On`), `PARAM_CHn_fxSend`, `PARAM_Reverb_DryWet` (level steps -141..0) | `parameter-model.md` sections 1.2, 1.4, `dsp-comp-levels.md` sections 4, 5 |
| `connectedAG01/03/06` follow the demo model when offline (demo starts as AG06MK2), so one of them is always true | `app-services.md` (ConnectionWatcher) |
| `AGScreen` safe-area margins, orientation rule, `optimizePointSize` | `app-services.md` (AGScreen) |

### 9.2 Still open

1. `YQEqGraphCalc` internals are not covered by any part: the point count and x spacing of `generateGraphPath`, the axis mappings (assumed log frequency, linear dB), and the exact positions and label strings returned by `xScaleLines([1])` / `yScaleLines(10)`. The same for `YQCompGraphCalc.xScaleLines(20)` / `yScaleLines(20)` and its path sampling (the curve formula itself is in `dsp-comp-levels.md` section 7).
2. Does the enum key `YQEqGraphCalc.Band5HPF` exist? If not, the EQ type dropdown keeps the previous band's icon when band "H" is selected (2.14).
3. `CompGraph` passes `Threshold` raw and `Ratio` as `value/maximum`; confirm against the comp parameter scaling in `parameter-model.md` that this is what `setCompParam` expects.
4. Meters: the dB meaning of the raw meter byte, and whether the device applies ballistics or peak hold before sending (the app applies none). `parameter-model.md` lists the same question.
5. Which Qt Quick Controls 2 style is active (no `qtquickcontrols2.conf` in the resources). Slider padding (assumed 6) and scroll-bar thickness (assumed 8) depend on it, and with them a few "≈" pixel values.
6. On every connect/disconnect the preset lists reset the highlighted tile and `currentPresetIndex` to 0 without a recall (4.3). Whether the device state then corresponds to preset 0 is not determined by the UI.
7. `PARAM_Amp_highLow` polarity: the UI writes the segment index, with index 0 labelled "HIGH" and index 1 "LOW", while `dsp-ampsim.md` (section 1 table, id 67) finds that the DSP treats 1 as High and 0 as Low. As coded, the labels are therefore the reverse of the DSP meaning. Worth one check on real hardware before deciding whether a rebuild keeps or corrects this.

# AG Controller 1.0.2 — strings, images and fonts

Source: the extracted Qt resource tree (`qrc/`): `lang/*.qm`, `image/*.svg`, `font/*.otf`, and every `qsTr()` / `QT_TR_NOOP()` call in the QML.
Companion to `ui-shell-and-menu.md`. Everything here is decoded from the shipped files; nothing is reconstructed from memory.

## 1. Translation catalogues

### 1.1 Files and format

| File | Size (bytes) | `Language` section | Message records | Records with a NULL translation | Other sections |
|---|---|---|---|---|---|
| `lang/lang_en_US.qm` | 8791 | `en_US` | 86 | 40 | Hashes 688 B, Messages 8060 B, NumerusRules 2 B (`01 01` = "n == 1") |
| `lang/lang_ja_JP.qm` | 7992 | `ja_JP` | 88 | 2 | Hashes 704 B, Messages 7252 B |
| `lang/lang_zh_CN.qm` | 6867 | `zh_CN` | 87 | 3 | Hashes 696 B, Messages 6135 B |

Format notes (standard Qt 5 `.qm`, as written by `lrelease`): 16-byte magic `3C B8 64 18 CA EF 9C 95 CD 21 1C BF 60 A1 BD DD`, then tagged sections (`0xA7` Language, `0x42` Hashes, `0x69` Messages, `0x88` NumerusRules), each `tag(1) + length(u32 BE) + body`. A message record is a run of tagged fields ending in tag `0x01`: `0x03` translation (u32 length + UTF-16BE; length `0xFFFFFFFF` = NULL string), `0x08` comment, `0x06` source text, `0x07` context (all UTF-8 with u32 length). Every record in these three files carries a context, a source string and an empty comment; there are no plural forms and no disambiguation comments. The catalogues were read with a small throwaway `.qm` parser.

### 1.2 How to read the table

- **Context** is the QML file's base name (`main` for `main.qml`). Qt looks a string up by (context, source string).
- **Source string** is the literal passed to `qsTr()` in the QML. It is only a lookup key: **the English catalogue is not an identity mapping**. Several English UI texts differ from their keys (for example key `Speech` is shown as "Talk", key `High` as "Soprano", key `Load` as "YES"). A rebuild must use the `en_US` column, not the key.
- `∅` = the record exists but its translation is NULL. Qt then returns the source string unchanged, so the UI shows the key text. `∅ (no record)` = the catalogue has no record at all; same visible result.
- `␠` marks a literal space character. A cell that is only `␠` is a translation consisting of one space (the text is deliberately blank in that language).
- **Scope**: `shell` = contexts owned by the shell/menu spec; `other` = Simple-mode and Sound Check contexts (documented by the other parts, listed here so the table is complete).
- The 14 keys `SoundTestMain / ag01_1 … ag06_4b` are symbolic ids, not English text.

### 1.3 Complete table (88 distinct keys)

| # | Context | Scope | Source string (lookup key) | en_US | ja_JP | zh_CN |
|---|---|---|---|---|---|---|
| 1 | AGAlert | shell | Cancel | ∅ | キャンセル | 取消 |
| 2 | AGAlert | shell | OK | ∅ | OK | 好 |
| 3 | AGNavigationControllerView | shell | *(empty string)* | ∅ | ∅ | ∅ (no record) |
| 4 | AGReverbButton | other | Reverb | ∅ | リバーブ | 混响 |
| 5 | AGSoundTestButton | other | Cannot be used offline | ∅ | オフラインでは使用できません | 此功能不可脱机使用 |
| 6 | AGSoundTestButton | other | connect to AG. | ∅ | AGと接続してください。 | 请连接到您的AG。 |
| 7 | AGSoundTestButton | other | Sound Check | ∅ | サウンドチェック | 检查试听 |
| 8 | ConsoleFileView | shell | Add | ∅ | 追加 | 增加 |
| 9 | ConsoleFileView | shell | Console Files | ∅ | コンソールファイル | 调音台预设 |
| 10 | ConsoleFileView | shell | Done | ∅ | 完了 | 完成 |
| 11 | ConsoleFileView | shell | Edit | ∅ | 編集 | 编辑 |
| 12 | ConsoleFileView | shell | Load | YES | ロードする | 确认 |
| 13 | ConsoleFileView | shell | Load the selected file? | ∅ | 選択されたファイルをロードしますか？ | 是否加载所选预设？ |
| 14 | ConsoleFileView | shell | Rename | ∅ | リネーム | 重命名 |
| 15 | ConsoleFileView | shell | The number of Console Files that can be created is 9. | 9 is number of Console Files that can be created.␠ | コンソールファイルは最大 9個 までです。 | 可创建的预设上限为 9个。 |
| 16 | ConsoleFileView | shell | Unable to create a Console File | ∅ | コンソールファイルを作成できません。 | 无法创建此预设 |
| 17 | ConsoleFileView | shell | You will be forced to switch to the Detail screen. | It will overwrite the configuration of your AG and the app will be switched to the Detail mode. | 本体の設定が上書きされ、 Detail モードへ切り替わります。 | 强制切换到DETAIL MODE。 |
| 18 | ConsoleFileView | shell | You will be forced. | ␠ | 本体の設定が上書きされます。 | 加载选定预设 |
| 19 | ContentArea | other | Sing | Sing | 歌う | 唱歌 |
| 20 | ContentArea | other | Speech | Talk | 話す | 语音 |
| 21 | ContentArea | other | What is your content? | Do you plan to: | 使い方はどちら？ | 声音内容 |
| 22 | ExplanationPage | other | NEXT | NEXT ＞＞ | 次へ ＞＞ | 下一步 ＞＞ |
| 23 | ExplanationPage | other | Playback | ∅ | 再生 | 回放 |
| 24 | ExplanationPage | other | Stop | ∅ | 停止 | 停止 |
| 25 | FileNameEditView | shell | Cancel | ∅ | キャンセル | 取消 |
| 26 | FileNameEditView | shell | Done | ∅ | 完了 | 好 |
| 27 | main | shell | *(empty string)* | ∅ | ∅ | ∅ |
| 28 | main | shell | Application must overwrite the configuration. | Application must overwrite the configuration. | 本体の設定をアプリの設定で上書きします。 | 点击应用将会覆盖原有设置。 |
| 29 | main | shell | Are you sure you want to exit? | ∅ | 終了しますか？ | 确定退出吗？ |
| 30 | main | shell | Don't show again. | ∅ | 次回から表示しない | 不再提醒 |
| 31 | main | shell | Quit | ∅ | 終了 | 退出 |
| 32 | main | shell | The setting value will remain in the AG. | ∅ | 設定したパラメーターはAG本体に保存されます。 | 当前设置参数将被保留在设备中。 |
| 33 | main | shell | title back | " | 本体の設定がアプリの設定と異なります。 | ”不一致 |
| 34 | main | shell | title front | The configuration is different from your " | ␠ | 当前软件设置与“ |
| 35 | MicrophoneArea | other | Condenser | Condenser | コンデンサー | 电容话筒 |
| 36 | MicrophoneArea | other | Dynamic | Dynamic | ダイナミック | 动圈话筒 |
| 37 | MicrophoneArea | other | HeadSet | HeadSet | ヘッドセット | 耳麦 |
| 38 | MicrophoneArea | other | Which type is your microphone? | Is your microphone: | お使いのマイクは？ | 话筒类型 |
| 39 | NavigationBar | shell | The Preset setting value changes. Are you sure? | CH1 and reverb settings will be changed. Is it OK? | CH1とリバーブの設定が変更されます。よろしいですか？ | 参数已改动。确定吗？ |
| 40 | OptoutView | shell | Allow Data To Be Sent | ∅ | データ送信の許可 | ∅ |
| 41 | OptoutView | shell | Privacy | ∅ | プライバシー | 隐私 |
| 42 | OptoutView | shell | The Software sends non-personally identifying anonymous usage data to third party vendors solely for Yamaha to analyze and improve the Software and relevant product or service. Yamaha and the third party vendors may collect and store statistic data, including type of device and its OS version, access countries, number of users, date and time of each user request, and other information about how you interact with the Software using Google Analytics. (Google Analytics is authorized by Google [Alphabet Inc].) | ∅ | 本ソフトウェアおよび製品やサービスの品質を向上させる目的で、本ソフトウェアは個人を特定できない匿名の利用情報を第三者に送信します。ヤマハおよび当該第三者はデバイス種別やそのOSバージョン、アクセス国、ユーザー数およびアクセス日時などを含めた本ソフトウェアの利用に関する情報をGoogle アナリティクスを利用して統計情報として収集保存します。(Google アナリティクスは、Google Inc.が提供するサービスです。) | ∅ |
| 43 | RecordingPage | other | Completed | ∅ | 録音を完了しました。 | 停止 |
| 44 | RecordingPage | other | NEXT | NEXT ＞＞ | 次へ ＞＞ | 下一步 ＞＞ |
| 45 | RecordingPage | other | re-recording | Re-Rec | 再録音 | 再次录音 |
| 46 | RecordingPage | other | Record for 5 seconds. Continue speaking into the microphone. | Record for 5 seconds. Keep talking into the microphone. | 5秒間録音します。マイクに向かって話し続けてください。 | 请面对话筒，进行5秒录制。 |
| 47 | RecordingPage | other | Record your own voice. | ∅ | 録音を開始します。 | 录制您的声音。 |
| 48 | RecordingPage | other | Recording | ∅ | 録音中 | 再录一次 |
| 49 | RecordingPage | other | Start recording | Start Rec | 開始 | 开始录音 |
| 50 | RecordingPage | other | Stop | ∅ | 停止 | 停止 |
| 51 | RootView | shell | Console Files | ∅ | コンソールファイル | 调音台预设 |
| 52 | RootView | shell | License | ∅ | ライセンス | 许可 |
| 53 | RootView | shell | Menu | ∅ | メニュー | 目录 |
| 54 | RootView | shell | Privacy | ∅ | プライバシー | 隐私 |
| 55 | RootView | shell | Settings | ∅ | 設定 | 设置 |
| 56 | RootView | shell | User Guide | ∅ | ユーザーガイド | 使用指南 |
| 57 | SettingView | shell | Assignable foot switch | Assignable foot switch | アサイナブルフットスイッチ | 踏板控制目标选择 |
| 58 | SettingView | shell | Chinese | 简体中文 / Chinese, Simplified | 简体中文 / 簡体中国語 | 简体中文 / 简体中文 |
| 59 | SettingView | shell | English | English / English | English / 英語 | English / 英语 |
| 60 | SettingView | shell | Japanese | 日本語 / Japanese | 日本語 / 日本語 | 日本語 / 日语 |
| 61 | SettingView | shell | Language | ∅ | 言語 | 语言 |
| 62 | SettingView | shell | Settings | ∅ | 設定 | 设置 |
| 63 | SoundTestInputMeter | other | Good | ∅ | 適正 | 适中 |
| 64 | SoundTestInputMeter | other | Loud | Too Loud | 大きい | 偏大 |
| 65 | SoundTestInputMeter | other | Low | Low | 小さい | 偏小 |
| 66 | SoundTestMain | other | Access to the microphone is not allowed | ∅ (no record) | マイクへのアクセスが許可されていません。 | 麦克风不可用 |
| 67 | SoundTestMain | other | ag01_1 | Set the MIC GAIN switch to the MID position. | MIC GAIN スイッチを MID の位置に合わせます。 | 使用话筒试音，调整Level旋钮，请确保下方的电平表指示在合适的范围内。 |
| 68 | SoundTestMain | other | ag01_2 | While speaking into the microphone, adjust the volume using the level knob so that the level indicator below is in the proper range. | マイクに向かい声を出しながら下のレベルメーターが適正範囲になるように、マイクのレベルツマミを調節します。 | 调整Level旋钮，请确保下方的电平表指示在合适的范围内。 |
| 69 | SoundTestMain | other | ag01_3a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| 70 | SoundTestMain | other | ag01_3b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| 71 | SoundTestMain | other | ag03_1 | Set the level fader to the position indicated by the bold line. | レベルフェーダーを太線の位置に合わせます | 请将Level推子推至粗线所标注的位置 |
| 72 | SoundTestMain | other | ag03_2 | While speaking into the microphone, turn the GAIN knob clockwise until the PEAK LED lights up in red momentarily. | マイクに向かい声を出しながら PEAK LED が一瞬赤く点灯する程度まで GAIN ツマミを右に回します。 | 使用话筒试音，并向右旋转GAIN旋钮，直到在最大声演唱或演奏时，对应PEAK灯短促闪烁。 |
| 73 | SoundTestMain | other | ag03_3 | Adjust the level fader so that the level indicator below is in the proper range. | 下のレベルメーターが適正範囲になるように、レベルフェーダーを調節します。 | 调整Level推子和GAIN旋钮，请确保下方的电平表指示在合适的范围内。 |
| 74 | SoundTestMain | other | ag03_4a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| 75 | SoundTestMain | other | ag03_4b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| 76 | SoundTestMain | other | ag06_1 | Set the microphone level knob to the 3 o'clock position. | マイクのレベルツマミを3時の位置に合わせます。 | 请将Level旋钮旋转至3点钟位置。 |
| 77 | SoundTestMain | other | ag06_2 | While speaking into the microphone, turn the GAIN knob clockwise until the PEAK LED lights up in red momentarily. | マイクに向かい声を出しながら PEAK LED が一瞬赤く点灯する程度まで GAIN ツマミを右に回します。 | 使用话筒试音，并向右旋转GAIN旋钮，直到在最大声演唱或演奏时，对应PEAK灯短促闪烁。 |
| 78 | SoundTestMain | other | ag06_3 | Adjust the level knob so that the level indicator below is in the proper range. | 下のレベルメーターが適正範囲になるように、レベルツマミを調節します。 | 调整Level和 GAIN 旋钮，请确保下方的电平表闪烁在适当的范围内。 |
| 79 | SoundTestMain | other | ag06_4a | Set the USB input volume knob to the 3 o'clock position. | USB入力音量ツマミを３時の位置に合わせます。 | 播放已录制的声音片段，请调整USB输入的音量 |
| 80 | SoundTestMain | other | ag06_4b | Adjust the volume of your headphones while playing back the recorded sound. | 録音した音を再生しながらヘッドフォンの音量を調節してください。 | 播放已录制的声音片段，请调整耳机的音量 |
| 81 | SoundTestMain | other | By recording and playing back your own voice, you can check and adjust the volume of your own voice being delivered. | By recording and playing back your own voice, you can hear and adjust the volume of your own voice that you would be broadcasting. | 自分の声を録音・再生し、調整後の音を確認できる機能です。配信前の確認にお使いください。 | 通过播放已录制的声音，您可以检查和调整您声音的音量。 |
| 82 | SoundTestMain | other | CLOSE | ∅ | 閉じる | 关闭 |
| 83 | SoundTestMain | other | NEXT | NEXT ＞＞ | 次へ ＞＞ | 下一步 ＞＞ |
| 84 | SoundTestMain | other | Please allow access to the microphone from the settings screen. | ∅ (no record) | 設定画面からマイクへのアクセスを許可してください。 | 请在“设置”中开启使用权限。 |
| 85 | VocalPitchArea | other | High | Soprano | ソプラノ | 高音 |
| 86 | VocalPitchArea | other | Low | Bass/Tenor | バス/テナー | 低音/次中音 |
| 87 | VocalPitchArea | other | Middle | Alto | アルト | 中音 |
| 88 | VocalPitchArea | other | What is vocal pitch? | What is your voice range? | あなたの声は？ | 您的声音范围？ |

### 1.4 Cross-check against the QML

Every `qsTr("…")` / `QT_TR_NOOP("…")` literal in all QML files was matched against the table (with a throwaway cross-reference script).

| Finding | Detail |
|---|---|
| String used in QML but missing from all three catalogues | `LicenseView`: `qsTr("Lisence")` (sic). It is the navigation-bar title of the licence screen, so that title reads **"Lisence"** in every language. Note the menu row that opens it uses `RootView / License`, which is translated. |
| Catalogue records with no use | `main / ""` and `AGNavigationControllerView / ""` (empty source, NULL translation; `lupdate` artefacts). |
| Dynamic lookup | `RootView` row titles are declared with `QT_TR_NOOP` and translated at display time with `qsTr(name)` in context `RootView`. |
| Split sentence | `main / title front` + short model name + `main / title back` builds the hash-mismatch alert title. en_US: `The configuration is different from your "` + name + `"`. ja_JP: `␠` + name + `本体の設定がアプリの設定と異なります。`. zh_CN: `当前软件设置与“` + name + `”不一致`. |
| Language names | `SettingView / English, Japanese, Chinese` are translated to a two-part label "native name / name in the current UI language", e.g. en_US shows `English / English`, `日本語 / Japanese`, `简体中文 / Chinese, Simplified`. |
| zh_CN falls back to English | `OptoutView / Allow Data To Be Sent` and the long privacy explanation have NULL zh_CN translations (that screen is iOS-only anyway). |
| Catalogue entries that look mismatched (shipped as is) | zh_CN `RecordingPage / Completed` → 停止 ("stop") and `RecordingPage / Recording` → 再录一次 ("record again"); zh_CN `SoundTestMain / ag01_1` and `ag01_3a/4a/…` texts do not correspond to the English steps. Reproduce or fix deliberately. |

### 1.5 Hard-coded (untranslated) UI text in the shell scope

These strings are literals in the QML and never pass through the translator.

| Text | Where | Notes |
|---|---|---|
| `AG Controller` | window title (`main.qml`); menu row prefix | |
| `DEMO` | navigation bar badge when offline | |
| `Detail` / `Simple` | mode-switch button label | Shows the mode the button switches *to*. |
| `AG01` / `AG03` / `AG06` (confirmed by `app-services.md` 1.6) | navigation bar title and its drop-down | Actual strings come from `AGProductInfo.convertToShortModelName(AGProductInfo.AGxx.modelName)`; see open questions in the shell spec. |
| `AG Controller: V` + `Qt.application.version` | menu, version row | The binary sets the version to `1.0.4`, so the row reads "AG Controller: V1.0.4" (`app-services.md` §7). |
| `Firmware: ` + `ConnectionWatcher.firmwareVersion` | menu, firmware row | |
| `(C) 2021 Yamaha Corporation` | menu copyright row; `SplashView`; `EULAView` | |
| `REVERB`, `CH 1 MUTE ON/OFF` | Settings → Assignable foot switch rows | |
| `AG MK2 Only` | Settings, badge over the disabled foot-switch section | |
| `E` | `EditMark` glyph | |
| `NEXT` | `EULAView` button | |
| `End User License Agreement` / `ソフトウェア使用許諾契約書`; `I agree to <link>the End User License Agreement</link>, which I have read and understand.` / `私は<link>ソフトウェア使用許諾契約書</link>の内容を確認し理解しました。`; `Privacy Policy` / `プライバシーポリシー`; `I agree to <link>the Privacy Policy</link>, which I have read and understand.` / `私は<link>プライバシーポリシー</link>の内容を確認し理解しました。`; `I agree` / `同意します` | `EULAView` | Chosen by the **system** locale (`Qt.locale().name === "ja_JP"` → Japanese, anything else → English), not by the in-app language. iOS only. |

## 2. Image inventory (`image/`, 74 SVG files)

All files are SVG. None declares `width`/`height` except the two `splash_*` files; the size column is the `viewBox` (user units = logical pixels at 1×). "QML reference" is a literal path found in the QML; files with no literal reference are presumably served from C++ (see the note under the table). Colour suffixes: `_navy` = `#181A1E`, `_gr` = `#5A626B`, `_wh` = `#FFFFFF` (single flat fill; in QML the icons are re-tinted with a `ColorOverlay`, so the suffix mostly matters before tinting).

### 2.1 Logos, backgrounds, controls

| File | viewBox (w × h) | Depicts | QML reference |
|---|---|---|---|
| `logo_yamaha.svg` | 90.1 × 19.6 | Yamaha tuning-fork emblem in a ring followed by the "YAMAHA" wordmark; no fill attribute, so black. | `view/EULAView.qml`, `view/menu/SplashView.qml` (drawn 20 px high, aspect preserved) |
| `logo_AG.svg` | 175.4 × 44.4 | "AG" product logotype: wide italic outlined letters, white. | `view/menu/SplashView.qml` (42 px high, centred) |
| `splash_upper_back.svg` | 426.67 × 378.67 (also `width`/`height`) | Plain light panel: vertical gradient `#ffffff` → `#898d90` under a full-size `#eef1f4` layer at 85 % opacity; net result roughly `#f1f3f6` (top) to `#dfe2e5` (bottom). No shapes. | `view/EULAView.qml` (upper 70 % of the screen, stretched) |
| `splash_lower_back.svg` | 426.67 × 378.67 (also `width`/`height`) | Plain dark panel: vertical gradient `#888c8f` → `#2a2d30` under a `#292d30` layer at 41 % opacity; net roughly `#616568` (top) to `#2a2d30` (bottom). | `view/EULAView.qml` (lower 30 %) |
| `back_keyboard.svg` | 290 × 23 | Thin horizontal strip of a piano keyboard, `#5A626B`. | `view/simple/VocalPitchArea.qml` |
| `back_fader.svg` | 257.6 × 28.6 | White horizontal track line with three rounded-square stops (left, centre, right): background of a three-position slider. Fills `#FFFFFF`/`#FEFFFF`→`#F8F9FB`. | none found |
| `btn_off.svg` | 89.4 × 89.4 | Squircle (superellipse) button face, off state: white → `#F7F9FB` vertical gradient with white rim. | none found |
| `btn_on.svg` | 89.4 × 89.4 | Same squircle, on state: coral red `#E7736E` → `#E56A64` gradient with white rim. | none found |
| `icon_launch.svg` | 18 × 18 | "Open externally" glyph: square with an arrow leaving its top-right corner, `#E7E7E8`. | `view/menu/RootView.qml` (User Guide row, 16 × 16, tinted `#aaaaaa`) |

### 2.2 EQ band-type glyphs (white line art)

| File | viewBox | Depicts | QML reference |
|---|---|---|---|
| `icon_Peak_Dip.svg` | 13 × 12.8 | Horizontal line passing through a lozenge (peak above / dip below). | `view/detail/detail/EQEditorLayout.qml` (value 0) |
| `icon_LowShelf.svg` | 11 × 13 | Two short horizontal ends at the left (one high, one low) converging to a single line on the right: low shelf boost/cut. | same file (value 1) |
| `icon_HighShelf.svg` | 11 × 13 | Mirror image: single line from the left splitting to a high and a low end at the right. | same file (value 2) |
| `icon_HighPass.svg` | 12.7 × 8.4 | Line rising diagonally from bottom-left, then flat to the right. | same file (value 3) |
| `icon_LowPass.svg` | 13.9 × 8.8 | Flat line from the left, then falling diagonally to bottom-right. | same file (value 4) |

### 2.3 Simple-mode and preset icons

| File(s) | viewBox | Depicts | QML reference |
|---|---|---|---|
| `icon_dynamic_gr.svg`, `_navy`, `_wh` | 21.4 × 50 | Hand-held dynamic microphone, upright (ball grille, tapered body). | `_gr`: `view/simple/MicrophoneArea.qml`; others none found |
| `icon_condencer_gr.svg`, `_navy`, `_wh` (sic, "condencer") | 24.5 × 42.3 | Desktop/studio condenser microphone: capsule in a U-shaped yoke on a short stand. | `_gr`: `view/simple/MicrophoneArea.qml`; others none found |
| `icon_headset_gr.svg`, `_navy`, `_wh` | 40.9 × 41.5 | Over-ear headphones / headset seen from the front. | `_gr`: `view/simple/MicrophoneArea.qml`; others none found |
| `icon_speech_1_gr.svg`, `_navy`, `_wh` | 47.8 × 35.2 | Disc with a wedge-shaped open mouth facing left ("Pac-Man" head) with three short rays coming out: talking. | `_gr`: `view/simple/ContentArea.qml`; others none found |
| `icon_speech_2_gr.svg`, `_navy`, `_wh` | 38 × 34.6 | Rounded-rectangle speech bubble with three dots. | none found |
| `icon_sing_1_gr.svg`, `_navy`, `_wh` | 32.2 × 42.3 | Single eighth note. | none found |
| `icon_sing_2_gr.svg`, `_navy`, `_wh` | 40 × 40 | Round speech bubble containing a beamed pair of notes. | none found |
| `icon_sing_3_gr.svg`, `_navy`, `_wh` | 46.8 × 35.2 | Same open-mouthed disc as `speech_1`, with an eighth note in front of the mouth: singing. | `_gr`: `view/simple/ContentArea.qml`; others none found |
| `icon_AG_navy.svg`, `_wh` | 61.9 × 35.6 | Acoustic guitar silhouette, neck pointing up-right. | none found |
| `icon_EG_navy.svg`, `_wh` | 61.9 × 36.2 | Electric guitar silhouette (double-cutaway body with control dots), neck up-right. | none found |
| `icon_EB_navy.svg`, `_wh` | 64.1 × 34.5 | Electric bass silhouette, neck up-right. | none found |
| `icon_ch_default_navy.svg` | 45 × 36 | Rounded dark tile with three horizontal slider tracks and knobs: generic channel settings. | none found |
| `icon_user_navy.svg` | 51.9 × 38.3 | Person (head and shoulders) beside four horizontal sliders: user preset. | none found |
| `icon_rev_default_navy.svg` | 62.258 × 35.367 | Three sound-wave arcs followed by the letters "REV". | none found |
| `icon_hall_navy.svg` | 52 × 42 | Concert hall: stage/curtain rectangle above two rows of seats. | none found |
| `icon_room_navy.svg` | 43 × 34.3 | Open isometric room (two walls and a floor) with a door and a window. | none found |
| `icon_stage_navy.svg` | 59 × 44.5 | Microphone on a stand on a small round stage under a fan of spotlight beams. | none found |

### 2.4 Sound Check illustrations (`SoundTest_*`, viewBox 238 × 238 each)

Full-colour drawings of a cropped part of the mixer's top panel inside a circle, with an arrow overlay showing which control to move. Orange arrows mark input-side controls, green arrows mark monitor/USB level controls. No literal reference in the QML: `view/simple/soundtest/SoundTestMain.qml` requests `image://cacheprovider/<ID>` with IDs `AG01_1…4`, `AG03_1…5`, `AG03MK2_1…5`, `AG06_1…5`, `AG06MK2_1…5`; the ID-to-file mapping lives in the C++ image provider (the file names match the IDs one to one if `AG` is replaced by `SoundTest_` and case is ignored, but that mapping is an inference).

| File | Depicts |
|---|---|
| `SoundTest_01_1.svg` | AG01 switch panel (YAMAHA badge at the top): MIC GAIN slide switch (LOW / MID / HIGH) highlighted with an orange ring; STREAMING OUT (MIC / INPUT MIX / LOOPBACK) and MIX MINUS (OFF / ON) switches below. |
| `SoundTest_01_2.svg` | AG01 front: mic mute button, mic level knob with an orange double arrow, REV button. |
| `SoundTest_01_3.svg` | AG01 front, lower knobs: the middle (USB/music input) knob with a green double arrow; headphone knob below. |
| `SoundTest_01_4.svg` | Same view, green double arrow on the bottom (headphone) knob. |
| `SoundTest_03_1.svg` | First-generation AG03, CH1 strip: level fader with an orange upward arrow to the bold line; COMP/EQ and EFFECT buttons. |
| `SoundTest_03_2.svg` | AG03 CH1: +48V, PEAK LED lit, GAIN knob with an orange arrow; fader below. |
| `SoundTest_03_3.svg` | Same view, plus an orange double arrow along the level fader. |
| `SoundTest_03_4.svg` | AG03 right side: TO PC switch, MONITOR section; green double arrow on the USB/computer level knob. |
| `SoundTest_03_5.svg` | Same view, green double arrow on the headphone (MONITOR) knob. |
| `SoundTest_03mk2_1.svg` | AG03MK2 CH1 strip (COMP/EQ, REVERB, MUTE buttons): fader with an orange upward arrow. |
| `SoundTest_03mk2_2.svg` | AG03MK2 CH1: PEAK LED lit, GAIN knob with an orange arrow. |
| `SoundTest_03mk2_3.svg` | Same view, plus an orange double arrow along the fader. |
| `SoundTest_03mk2_4.svg` | AG03MK2 right side (STREAMING OUT switch, MIX MINUS, MONITOR): green double arrow on the USB level knob. |
| `SoundTest_03mk2_5.svg` | Same view, green double arrow on the headphone knob. |
| `SoundTest_06_1.svg` | First-generation AG06, CH1/CH2 strips (COMP/EQ, AMP SIM, EFFECT, PEAK): orange arrow on the CH1 level knob. |
| `SoundTest_06_2.svg` | AG06 CH1: GAIN knob with an orange arrow, PEAK LED lit. |
| `SoundTest_06_3.svg` | AG06 CH1: orange arrows on GAIN and on the level knob. |
| `SoundTest_06_4.svg` | AG06 right side (MONITOR MUTE, MONITOR): green double arrow on the USB level knob. |
| `SoundTest_06_5.svg` | Same view, green double arrow on the headphone knob. |
| `SoundTest_06mk2_1.svg` | AG06MK2 CH1/CH2 strips (COMP/EQ, AMP SIM, REVERB, MUTE): orange arrow on the CH1 level knob. |
| `SoundTest_06mk2_2.svg` | AG06MK2 CH1: GAIN knob with an orange arrow, PEAK LED lit. |
| `SoundTest_06mk2_3.svg` | AG06MK2 CH1: orange arrows on GAIN and on the level knob. |
| `SoundTest_06mk2_4.svg` | AG06MK2 right side (MIX MINUS, MONITOR): green double arrow on the USB level knob. |
| `SoundTest_06mk2_5.svg` | Same view, green double arrow on the headphone knob. |

### 2.5 Images with no literal QML reference

`back_fader`, `btn_on`, `btn_off`, every `_navy` and `_wh` icon, `icon_speech_2_*`, `icon_sing_1_*`, `icon_sing_2_*`, `icon_AG/EG/EB_*`, `icon_ch_default`, `icon_user`, `icon_rev_default`, `icon_hall/room/stage`, and all `SoundTest_*` files are not named anywhere in the QML. The QML obtains image URLs at run time from the backend in three places, which is the likely route for most of them (to be confirmed in the binary):

- Confirmed by `presets-and-scenes.md` 4.9: the category-to-icon table returns `icon_ch_default_navy`, `icon_dynamic_navy`, `icon_condencer_navy`, `icon_headset_navy`, `icon_EG_navy`, `icon_AG_navy`, `icon_EB_navy`, `icon_user_navy` for channels and `icon_rev_default_navy`, `icon_hall_navy`, `icon_stage_navy`, `icon_room_navy`, `icon_user_navy` for reverb. The `_wh` icons, `icon_speech_2_*`, `icon_sing_1_*`, `icon_sing_2_*` and the unused `_gr`/`_navy` variants remain without a known user.
- `DetailModePresetData.channelImageSource(category)`, `DetailModePresetData.reverbImageSource(category)`, `DetailModePresetData.channel1/channel2/reverb.currentPresetImageSource` (preset icons in Detail mode);
- `image://cacheprovider/<ID>` (Sound Check illustrations);
- none found for `back_fader`, `btn_on`, `btn_off` (possibly unused leftovers from an earlier Simple-mode design).

Contact-sheet renders used for the descriptions: `render/icons.svg.png` (temporary files, not kept), `render/soundtest.svg.png` (temporary files, not kept), `render/rest.svg.png` (temporary files, not kept).

## 3. Fonts (`font/`)

| File | Size (bytes) | Family / style (name table) | PostScript name | Version | Format | Metrics | Licence |
|---|---|---|---|---|---|---|---|
| `NotoSansCJKjp-Regular.otf` | 16,427,228 | Noto Sans CJK JP / Regular (weight class 400) | `NotoSansCJKjp-Regular` | 1.004 | OpenType CFF (`OTTO`), 65,535 glyphs | 1000 units/em; hhea ascender 1160, descender −320, line gap 0 (line height 1.48 em); typo ascender 880, descender −120 | SIL Open Font License 1.1 (Adobe, 2014–2015) |
| `NotoSansCJKjp-Bold.otf` | 16,998,140 | Noto Sans CJK JP / Bold (weight class 700) | `NotoSansCJKjp-Bold` | 1.004 | same | same | same |

Use in the app: `AGText` (the single text widget) sets `font.family: "Noto Sans CJK jp"` and switches `font.bold` per text style; there is no `FontLoader` in the QML, so the two files are registered by the C++ side (presumably `QFontDatabase::addApplicationFont(":/font/…")`). The only text not drawn with this family in the shell scope is the file-name `TextField` (application default font, 16 pt). The Japanese (`jp`) cut is used for all three languages; it covers the Chinese characters but with Japanese default glyph forms.

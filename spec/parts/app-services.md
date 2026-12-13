# Application services (non-DSP backend objects exposed to QML)

Everything here was read statically from the disassembly, the moc metadata and the QML sources, unless a line is
tagged **[D]** (checked by calling the original code through the harness). **[U]** = unverified / inferred.
Session/hash logic referenced here is specified in `session-and-sync.md`.

QML-facing API tables are taken from the Qt moc metadata (`staticMetaObject` of each class).

---------------------------------------------------------------------------------------------------------------------

## 1. Device layer

```
SyncThread ──IConnectionStateObserver──> DeviceManager ──IDeviceObserver──> YQDeviceList ──(QML signals)──> main.qml
                                             │ list<Device*>                    │ QList<YQDevice*>
                                             └ virtual "demo" Device            └ owned by ConnectionWatcher too
```

### 1.1 `Device` (plain C++ record, 0x78 bytes; 0x10000dd70..)

Fields with trivial getters/setters: `deviceId`, `deviceName`, `modelName`, `version` (all `std::string`),
`status` (`YQDevice::Status`), `metaData` (`QMap<QString,QVariant>`).

### 1.2 `DeviceManager` (singleton `instance()` 0x10000e7e0; implements `RASCAL::IConnectionStateObserver`)

| member | behaviour |
|---|---|
| constructor 0x10000e230 | empty device list + observer list; `createVirtualDevice()`; `CAGDSPCONNECTION::agdsp_registerObserver(this)` (which immediately replays the current link state: `onConnected` or `onDisconnected(model, 0)`). |
| `createVirtualDevice()` 0x10000e2e0 | appends a `Device` with `deviceId = "0"`, `deviceName = modelName = "Yamaha AG06MK2"`, `version = "V1.0.0"`, `status = Disconnected (0)`, `metaData = {"type": "virtual"}`. This is the offline **demo device**; it is never removed. |
| `addDevice(model, version)` 0x10000ea70 | new `Device`: `deviceId = std::to_string(deviceCount)` (so "1" for the first real device), `deviceName = modelName = model` (the string reported by the hardware), `version = version` (the 8-character MAIN version), `status = Connected (2)`, `metaData = {"type": "real"}`; append; every `IDeviceObserver::onDeviceAdded(dev)`. |
| `removeDevice()` 0x10000ee30 | finds the first device whose `metaData["type"] == "real"`; every observer `onDeviceRemoved(dev)`; erase it; stop. |
| `onConnected(model, version)` 0x10000f070 | `addDevice(model, version)`. |
| `onDisconnected(model, reason)` 0x10000f080 | `reason == 7` (hash mismatch) → every observer `onHashMismatched(model)` — nothing else; any other reason → `removeDevice()`. |
| `hashMismatched(model)` 0x10000f020 | same observer broadcast (not called by anything else in the binary [U]). |
| `addObserver(o)` 0x10000e860 | append and replay `onDeviceAdded` for every existing device (so every `YQDeviceList` starts with the virtual device). Null → 0x80000000. |
| `scanDevices()` | no-op (returns 0). |
| `connectTo(id)` 0x10000f100 | ignores the id; `CAGDSPCONNECTION::agdsp_connect()` = forced connect + full overwrite (blocks ≤ 2 s). |
| `disconnectFrom(id)` | no-op. |

`IDeviceObserver` vtable: +0x10 `onInitialized()`, +0x18 `onDeviceAdded(Device*)`, +0x20 `onDeviceRemoved(Device*)`,
+0x28 `onHashMismatched(const std::string&)`.

Because the SyncThread retries `connect()` every 3 s while disconnected, `onDisconnected(…, 2)` arrives periodically with
no device attached (harmless: no "real" device to remove), and `onDisconnected(model, 7)` arrives every ~3 s while a
mismatching device is attached and the user has not confirmed — **each one re-emits `hashMismatched`** to QML. How the
QML `AGAlert` behaves when `open()` is called while already open is in the UI part [U here].

### 1.3 `YQDevice` (QML type; wraps a `Device*`)

| property | type | access | notify |
|---|---|---|---|
| deviceId | QString | RW | deviceIdChanged() |
| deviceName | QString | RW | deviceNameChanged() |
| modelName | QString | RW | modelNameChanged(std::string modelName) |
| version | QString | RW | versionChanged() |
| metaData | QVariantMap | RW | metaDataChanged() |
| status | Status | RW | statusChanged() |

Signals also declared: `connected()`, `disconnected()` (return type `yerr_t`; no emitter found [U]).
Enum **`YQDevice.Status`**: `Disconnected = 0`, `Connecting = 1`, `Connected = 2`, `StatusMax = 3`.
Getters convert the `std::string` with `QString::fromUtf8`; with a null `Device*` they return "" / 0.
`setModelName(s)`: if different from the current name → `Device::setModelName`, emit `modelNameChanged(s)`.

### 1.4 `YQDeviceList` (QML type, creatable; implements `IDeviceObserver`)

| member | kind | behaviour |
|---|---|---|
| `devices` | property `QList<QObject*>`, READ, NOTIFY `devicesChanged()` | list of `YQDevice*` (virtual device first, then the real one if connected) |
| `devices()` | invokable | same list |
| `requestConnection()` | invokable 0x10007ef60 | `DeviceManager::instance()->connectTo("")` → forced connect / overwrite (synchronous, ≤ 2 s on the GUI thread) |
| `hashMismatched(QString modelName)` | signal | emitted from `onHashMismatched` (model name as reported by the device, UTF-8) |
| `statusChanged(YQDeviceList::Status status)` | signal | declared only; no emitter and no enum in the metadata [U] |

Constructor registers at `DeviceManager::addObserver`. `onDeviceAdded` → new `YQDevice(this, dev)`, append, emit
`devicesChanged()`. `onDeviceRemoved` → remove the `YQDevice` whose `deviceId` equals the removed device's id, emit
`devicesChanged()` [S, tail of the function not read line by line].

QML use (main.qml):
```qml
YQDeviceList { id: deviceList
    onHashMismatched: {
        const shortModelName = AGProductInfo.convertToShortModelName(modelName);
        alert.open(qsTr("title front")+shortModelName+qsTr("title back"),
                   qsTr("Application must overwrite the configuration."),
                   alert.buttonTitleOK, "", () => { deviceList.requestConnection() }, undefined)
    } }
```
i.e. a single-button alert; OK ⇒ the app's current parameter set is written to the device.

### 1.5 `ConnectionWatcher` (QML singleton; owns a private `YQDeviceList`)

| property | type | notify | value |
|---|---|---|---|
| connectedAG01 | bool | connectedAG01Changed | current device model == `AGProductInfo.AG01.modelName` |
| connectedAG03 | bool | connectedAG03Changed | model == `AG03.modelName` or `AG03mk2.modelName` |
| connectedAG06 | bool | connectedAG06Changed | model == `AG06.modelName` or `AG06mk2.modelName` |
| connectedAG1st | bool | connectedAG1stChanged | a **real** device is connected and its model == `AG03.modelName` or `AG06.modelName` ("AG03"/"AG06" = first generation) |
| online | bool | onlineChanged | a real device exists in the list |
| deviceModelName | QString | deviceModelNameChanged | real device's model name, else `"---"` |
| firmwareVersion | QString | firmwareVersionChanged | real device's version (8-char MAIN version), else `"---"` |

Slots/invokables: `demoDeviceNameChanged(std::string)` and `deviceListChanged()` (both just call
`updateConnectionStatus()`), `setDemoModelName(QString modelName)` (= `demoDevice()->setModelName(modelName)`).

`updateConnectionStatus()` (0x10000b940): "current device" = `realDevice()` (first `YQDevice` with
`metaData.type == "real"`) if any, otherwise `demoDevice()` (the one with `type == "virtual"`); the three
`connectedAG0x` flags are computed from the *current* device's model (so they are meaningful offline too — they then
describe the demo model); each property emits its change signal only when the value changes. Asserts
`0 < pDevices.size()` and `demoDevice != nullptr`.
Constructor: connects `YQDeviceList::devicesChanged → deviceListChanged` and
`demoDevice.modelNameChanged → demoDeviceNameChanged`; initial values `"---"`.

**Demo mode** (no hardware): the virtual device starts as "Yamaha AG06MK2" (⇒ `connectedAG06`). The navigation bar's
model dropdown (`ModelNameDropdownList.qml`: entries `convertToShortModelName` of AG01 / AG03 / AG06 model names =
"AG01", "AG03", "AG06"; initial index 2) is enabled only while `!ConnectionWatcher.online`; changing it calls
`ConnectionWatcher.setDemoModelName(AGProductInfo.AG01.modelName | AG03.modelName | AG06.modelName)`, i.e. the demo
model becomes "Yamaha AG01", "AG03" or "AG06". When a real device is online the dropdown index follows
`connectedAG01/03/06` (0/1/2). `connectedAG1st` stays false in demo mode. UI consequences of `connectedAG1st`
(seen in QML): Sound Test unavailable, "User Guide" menu entry removed, one setting disabled (SettingView.qml:83).

### 1.6 `AGProductInfo` (QML singleton) and `AGProduct`

`AGProduct`: CONST properties `modelName` (QString), `midiPortName` (QString).
`AGProductInfo` CONST properties (type `AGProduct*`):

| property | modelName | midiPortName |
|---|---|---|
| AG01 | "Yamaha AG01" | "AG01" |
| AG03mk2 | "Yamaha AG03MK2" | "AG03MK2" |
| AG06mk2 | "Yamaha AG06MK2" | "AG06MK2" |
| AG03 | "AG03" | "AG03" |
| AG06 | "AG06" | "AG06" |

(The `midiPortName` values are not what `SyncThread::searchDevice` uses — that list is "Yamaha AG01", "Yamaha AG03MK2",
"Yamaha AG06MK2", "AG06/AG03"; no reader of `midiPortName` was found in QML.)

Invokable `QString convertToShortModelName(QString modelName)` (0x10000a9e0):
`s.remove("Yamaha", Qt::CaseSensitive).remove("MK2", Qt::CaseSensitive).trimmed()` — all occurrences removed, then
leading/trailing whitespace stripped. "Yamaha AG03MK2" → "AG03"; "AG06" → "AG06". Reference: `reference/session.py`.

There are **no per-model capability flags** in `AGProductInfo`; model-dependent UI is driven by
`ConnectionWatcher.connectedAG01/03/06/1st` in QML (see UI parts). Sound-test illustration names found in the string
table (`AG01_1…4`, `AG03_1…5`, `AG06_1…5`, `AG03MK2_1…5`, `AG06MK2_1…5`) belong to the sound-test image list — see §6.

### 1.7 `YQSystemEvent` (QML type, creatable)

Signals: `presetRecalled()`, `consoleFileLoaded()`. No properties/invokables.
Constructor registers the object as scene-list observer and library-list observer at `CAGDSPCONNECTION`.
`onSceneLoaded(uint)` → emit `consoleFileLoaded()`; `onLibraryLoaded(uint)` → emit `presetRecalled()`; all other
observer callbacks (`onScene{Changed,Saved,Added,Removed}`, `onLibrary{Changed,Saved,Added,Removed,StateChanged}`) are
empty. QML (`LayoutView.qml`): `presetRecalled` → refresh the visible mode's UI; `consoleFileLoaded` → switch to detail
mode and refresh both.

---------------------------------------------------------------------------------------------------------------------

## 2. `AGScreen` (QML singleton)

| property | type | access | notes |
|---|---|---|---|
| window | QQuickWindow* | RW | set from main.qml `Component.onCompleted` (`AGScreen.window = rootWindow`) |
| safeAreaTopMargin / LeftMargin / BottomMargin / RightMargin | int | R, NOTIFY each | from the platform window's safe-area margins (QPlatformWindow virtual at vtable +0x48); 0 when there is no window/handle |
| orientation | Orientation | R, NOTIFY orientationChanged | |
| ready | bool | RW, NOTIFY readyChanged | plain stored flag set by QML when the first layout is done |

Enum **`AGScreen.Orientation`**: `Uninitialized = 0`, `Portrait = 1`, `Landscape = 2`.
Invokables: `updateSafeAreaMargins()`; `double optimizePointSize(double pointSize, int baseDpi)` =
`max(C, pointSize * baseDpi / QGuiApplication::primaryScreen()->logicalDotsPerInch())` with the constant C read from
0x10229a270 [U: value not dumped here].

`setWindow(w)` (0x10000b0d0): store; if non-null: `orientation = (geometry.width < geometry.height) ? Portrait :
Landscape`; if changed → `updateSafeAreaMargins()`, emit `orientationChanged()`; then connect `QWindow::widthChanged`
to a lambda (0x10000b2d0) that repeats the same computation. (Only width changes trigger re-evaluation.)

---------------------------------------------------------------------------------------------------------------------

## 3. `PermissionAccessor` (QML type, creatable; macOS implementation via AVFoundation)

| invokable | behaviour |
|---|---|
| `bool audioAuthorized()` | `[AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeAudio] == 3` (AVAuthorizationStatusAuthorized) |
| `bool requestAudioAccess()` | **blocking**: creates a dispatch semaphore, dispatches a block on the global queue (QoS background, identifier −0x8000) that calls `[AVCaptureDevice requestAccessForMediaType:AVMediaTypeAudio completionHandler:]`; the completion handler stores `granted` and signals; the caller waits forever on the semaphore and returns `granted`. |
| `void openAppSettings()` | `[[NSWorkspace sharedWorkspace] openURL:[NSURL URLWithString:@"x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone"]]` [URL string found in the binary; association with this call via the only CFString of that kind — U] |

Info.plist: `NSMicrophoneUsageDescription = "To use this feature, you need to allow access to the microphone input."`

---------------------------------------------------------------------------------------------------------------------

## 4. `FirebaseAnalyticsService` (QML singleton) — dummy on macOS, **no network**

`FirebaseAnalyticsService` derives from `DummyFirebaseAnalyticsService` and adds nothing. Invokables (all virtual):

| invokable | macOS implementation |
|---|---|
| `void initialize()` | empty function (shared no-op stub 0x10001a420) |
| `bool initialized()` | returns the byte at +0x10, which the constructor sets to false and nothing ever sets ⇒ always false |
| `void setEnabled(bool enabled)` | no-op |
| `void sendScreenViewEvent(bool simpleMode, bool portrait)` | no-op |
| `void sendDeviceConnectedEvent(QString deviceName, QString deviceVersion)` | no-op |

Both vtables (0x102cd92d0, 0x102cd9380) point these five slots at the same no-op/flag-getter code; the binary links
no Firebase framework [U: not exhaustively checked beyond these classes]. A rebuild can keep the object as an empty
shell or drop the calls. Call sites in QML: main.qml (initialize on start if `firstLunchFinished`, on EULA accept;
`sendScreenViewEvent(!detailMode, orientation === Portrait)` on ready/orientation/mode change;
`sendDeviceConnectedEvent(deviceModelName, firmwareVersion)` when online), OptoutView.qml (`setEnabled`).

---------------------------------------------------------------------------------------------------------------------

## 5. `YQLanguageSelector` (context property `YQLanguageSelector`, created in `main()`)

| property | type | access |
|---|---|---|
| currentLanguage | QString | RW, NOTIFY `currentLanguageChanged()` |
| languages | QVariantMap | CONST |

`languages` (static map, 0x100032630): `{"en_US": "English", "ja_JP": "日本語", "fr_FR": "Français", "zh_CN": "簡体字"}`.
Only three translation files are bundled: `:/lang/lang_en_US.qm`, `lang_ja_JP.qm`, `lang_zh_CN.qm` — **there is no
`lang_fr_FR.qm`**, and the settings UI (SettingView.qml) offers only en_US / ja_JP / zh_CN.
`defaultLanguage` = `"en_US"` (static initialiser 0x100032b30).

`setCurrentLanguage(lang)` (0x100031ee0):
1. if `lang == currentLanguage` → return (no signal).
2. `eff = languages.contains(lang) ? lang : "en_US"`.
3. if the owned `QTranslator` is not empty → `QCoreApplication::removeTranslator`.
4. `translator.load("lang_" + eff, ":/lang")`; on success `qDebug("language resource file load successed.")` and
   `QCoreApplication::installTranslator`; on failure only `qDebug("language resource file load error.")`.
5. `engine->retranslate()` (engine = `QQmlEngine::contextForObject(this)->engine()` if available, cached at +0x28;
   otherwise the cached/constructor-supplied engine).
6. `currentLanguage = eff`; emit `currentLanguageChanged()`.

The constructor calls `setCurrentLanguage("en_US")`. Persistence is done in QML: `Settings.currentLanguage`
(Qt.labs.settings) ↔ `YQLanguageSelector.currentLanguage` in both directions (main.qml). The stored default is `""`,
which maps to en_US by rule 2 — there is **no system-locale detection** in this class [S].

---------------------------------------------------------------------------------------------------------------------

## 6. Sound-test audio (QtMultimedia; all three are creatable QML types in `com.yamaha.ag2nd`)

Common device selection rule ("AG device"): a device whose name **contains** (case-sensitive `indexOf`) any of
`AGProductInfo.AG01.modelName` ("Yamaha AG01"), `AG03.modelName` ("AG03"), `AG06.modelName` ("AG06"). ("AG03"/"AG06"
also match "Yamaha AG03MK2"/"Yamaha AG06MK2".) If none matches, the system default device stays selected.

| item | value |
|---|---|
| record file (`AudioFileUtility::recordFileName()` 0x10001cf60) | first entry of `QStandardPaths::standardLocations(TempLocation)` + `"/AudioRecTest.wav"` ("" + that if the list is empty) |

### 6.1 `AudioInput` — invokable `openAG()` (0x10001d210)
`dev = QAudioDeviceInfo::defaultInputDevice()`; for each of `availableDevices(QAudio::AudioInput)`: if the name matches
the AG rule, `dev = that` (no early exit — the last match wins [S, from loop structure]);
`fmt = dev.nearestFormat(QAudioFormat())`; `m_input = new QAudioInput(dev, fmt, this)`; `m_input->start()` (pull mode,
returned QIODevice discarded). Nothing reads the samples: the only purpose is to keep the AG01's USB capture stream
open so that the device's meter point delivers data (QML comment: on AG01 the displayed meter's metering point is only
available via USB). Created/called only when `ConnectionWatcher.connectedAG01`.

### 6.2 `AudioRecorder` — invokables `startRecord()`, `stopRecord()`
Constructor: `QFile` member, `QAudioRecorder` (child), then `initInput()` (0x10001e230):
`setOutputLocation(QUrl::fromLocalFile(recordFileName()))`; first entry of `audioInputs()` matching the AG rule →
`setAudioInput(name)` (first match wins); encoder settings: codec `"audio/pcm"`, `setSampleRate(8000)`,
`setBitRate(16)`, `setChannelCount(2)`; `setEncodingSettings(audio, QVideoEncoderSettings(), "audio/x-wav")`.
`startRecord()` = `QMediaRecorder::record()`; `stopRecord()` = `QMediaRecorder::stop()`.
(The values 8000 / 16 are what the binary passes; what the macOS backend actually writes into the WAV header was not
observed [U].)

### 6.3 `AudioPlayer` — invokables `playSound()`, `stopSound()`
Constructor: `QTimer` (child), `QFile`, then `initOutput()` (0x10001d930): output device = default output, replaced by
any `availableDevices(QAudio::AudioOutput)` entry matching the AG rule; format: codec `"audio/pcm"`, 44100 Hz, 16-bit
sample size, 2 channels (byte order/sample type left at Qt defaults); `file.setFileName(recordFileName())`,
`file.open(ReadOnly)`; if the open succeeded and the device does not support the format →
`qWarning("Default format not supported - trying to use nearest")`, `fmt = dev.nearestFormat(fmt)`;
`m_output = new QAudioOutput(dev, fmt, this)`; `setBufferSize(40000)`.
**The WAV file is fed to the output raw, header included** (no WAV parsing; the playback format is fixed, not taken
from the file).

`playSound()` (0x10001df90): `setVolume(0.0)`; `m_output->start(&file)`; `QTimer::singleShot(50 ms)` →
`setVolume(1.0)` (mutes the first 50 ms, i.e. header/click); timer interval 5000 ms, `timeout` → *loop lambda*;
`timer.start()`.
Loop lambda (0x10001e0f0), every 5 s: `timer.stop()`; `file.close()`; `m_output->reset()`; `initOutput()`;
`setVolume(0)`; `start(&file)`; `singleShot(50 ms → setVolume(1.0))`; `timer.start()` — i.e. playback restarts from the
beginning every 5 seconds until stopped. (Note `initOutput()` allocates a new `QAudioOutput` each time; the previous
one stays parented to the player [S].)
`stopSound()`: `m_output->stop()`; `file.seek(0)`; `timer.stop()`.

### 6.4 QML flow (`view/simple/soundtest/SoundTestMain.qml`)
On becoming visible: create `AudioInput` (AG01 only), `AudioRecorder`, `AudioPlayer`; destroy them when hidden.
Start button: `permissionAccessor.requestAudioAccess()`; if refused → alert "Access to the microphone is not allowed" /
"Please allow access to the microphone from the settings screen." with OK → `openAppSettings()`; if granted → AG01:
`audioInput.openAG()` then page `page01_1`; AG03 → `page03_1`; AG06 → `page06_1`. Record/stop and play/stop buttons map
1:1 to the invokables. Sound Test is not offered for first-generation devices (`connectedAG1st`).

---------------------------------------------------------------------------------------------------------------------

## 7. `main()` (0x100042470) — start-up order

1. `applicationCount()` (0x100082c60: counts `NSWorkspace.runningApplications` whose bundle identifier equals the main
   bundle's) — if `> 1` → return immediately (**single-instance guard**; return value not checked here [U]).
2. `QCoreApplication::setAttribute(Qt::AA_EnableHighDpiScaling /*20*/, true)`.
3. `QGuiApplication app(argc, argv)` (Qt 5.15.5 ABI flag 0x50f05). Not a QApplication (no widgets).
4. `qputenv("QSG_RENDER_LOOP", "basic")`.
5. `setOrganizationName("Yamaha")`, `setOrganizationDomain("com.yamaha.music")`, `setApplicationVersion("1.0.4")`.
   `setApplicationName` is **not** called (Qt default = executable name "AGController").
   Version note: code says **"1.0.4"**; Info.plist says `CFBundleShortVersionString = 1.0`, `CFBundleVersion = 1.0.2`,
   bundle id `com.yamaha.music.AGController`, `LSMinimumSystemVersion = 10.15`. Where the QML shows the version is in
   the UI part (Qt.application.version would give "1.0.4") [U here].
6. `CGRascalApp::getInstance()->onInitialize()` — creates the DSP connection, parameter DB, MIDI, starts the
   SyncThread and issues the first connect request (see `session-and-sync.md`). This happens **before** any QML exists.
7. QML type registration, all version **1.0**:

   | URI | name | kind |
   |---|---|---|
   | com.yamaha.yqframework | YQParameterAccessor, YQMeterDataAccessor, YQParamID, YQMeterID, YQCompGraphCalc, YQEqGraphCalc, YQDevice, YQDeviceList, YQSystemEvent | type (in this order) |
   | com.yamaha.ag2nd | ConsoleFileListModel, PresetElement, PresetList, AudioInput, AudioRecorder, AudioPlayer, PermissionAccessor | type |
   | com.yamaha.ag2nd | AGScreen, AGProductInfo, ConnectionWatcher, DetailModePresetData, SimpleModePresetData, FirebaseAnalyticsService | singleton (`qmlInstance(QQmlEngine*, QJSEngine*)` callback returning the C++ static instance) |

   ("type" = one `qmlRegisterType`-family template instantiation each; creatable vs. uncreatable was not separated
   per class [U] — QML instantiates YQParameterAccessor, YQMeterDataAccessor, YQDeviceList, YQSystemEvent, AudioInput,
   AudioRecorder, AudioPlayer, PermissionAccessor, so those are creatable.)
8. Fonts: `QFontDatabase::addApplicationFont(":/font/NotoSansCJKjp-Regular.otf")`, then `":/font/NotoSansCJKjp-Bold.otf"`.
9. `QQmlApplicationEngine engine;` `YQLanguageSelector selector(&engine);`
   `engine.rootContext()->setContextProperty("YQLanguageSelector", &selector)`.
10. `engine.addImageProvider("cacheprovider", new ImageProvider)`.
11. `engine.rootContext()->setContextProperty("QML_DEBUG", false)` (constant false in this build; QML uses it for
    window size limits and debug shortcuts).
12. `qputenv("QML_XHR_ALLOW_FILE_READ", "1")`.
13. connect `QQmlApplicationEngine::objectCreated` to a lambda capturing the URL (standard Qt template: quit with −1
    when the root object failed to load [U: lambda body not read]); `engine.load(QUrl("qrc:/main.qml"))`.
14. `app.exec()`; afterwards `CGRascalApp::getInstance()->onFinalize()`; destructors.

Environment variables **read** by the app's own code: none found in `main()` (only the two `qputenv` writes above).
Persistent UI settings use `Qt.labs.settings` (`Settings {}` in QML) and therefore the organisation name/domain above
(on macOS: preferences domain derived from `com.yamaha.music` + application name [U: file not inspected]).

---------------------------------------------------------------------------------------------------------------------

## 8. Verification status and open points

* Everything in this file is **static analysis** (disassembly + moc metadata + QML source). Nothing here was executed:
  these classes need a running Qt application, AVFoundation or audio devices, which the harness rules exclude.
* `convertToShortModelName`, the `ConnectionWatcher` flag rules and the product table are mirrored in
  `reference/session.py` (static-only; self-consistency tests, not original-binary vectors).
* Unverified / not read in detail: `YQDeviceList::onDeviceRemoved` tail; `YQDeviceList::statusChanged`,
  `YQDevice::connected/disconnected` emitters (none found); the `objectCreated` lambda; `ImageProvider` (see UI/assets
  part); association of the `x-apple.systempreferences:…Privacy_Microphone` string with `openAppSettings` (it is the
  only such URL in the binary); exact QSettings file location; what model-name strings real hardware reports (the code
  expects "Yamaha AG01" / "Yamaha AG03MK2" / "Yamaha AG06MK2" for current devices and "AG03" / "AG06" for first
  generation — needs a device to confirm).

## Addendum (coordinator): who sets `AGScreen.ready`

Resolved from the binary (function at 0x10004ca40, the `QQmlApplicationEngine::objectCreated` handler installed by `main()`):

- If the created root object is null and the URL equals `qrc:/main.qml` → `QCoreApplication::exit(-1)`.
- Otherwise → `AGScreen::instance()->updateSafeAreaMargins()`, then `AGScreen::instance()->setReady(true)`.

`setReady` only emits `readyChanged` when the value changes. So `ready` becomes true exactly once, right after `main.qml`
has been instantiated (Settings already restored), which is what triggers the start-up Simple-mode preset recall and the
first screen-view analytics event. No QML assigns it. This answers open question 1 of `ui-shell-and-menu.md` and
question 5 of `ui-simple-mode.md`.

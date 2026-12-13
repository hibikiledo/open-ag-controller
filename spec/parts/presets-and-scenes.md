# Presets and scenes (AG Controller 1.0.2, macOS x86_64)

Scope: scene / library files (CSV), the scene cache, load / save / delete / rename, start-up restore, and the
QML-facing preset classes. Parameter IDs, CSV keys and the stored-int encoding are defined in
`parts/parameter-model.md`. Reference code: `reference/params.py` (scene section), vectors in
`reference/vectors/params.json`.

Verification legend: **[dyn]** executed in the harness against the original code, **[mem]** read from harness
process memory, **[static]** disassembly / static data only, **[file]** read from the shipped resource files.

## 4. Scene model

### 4.1 Scene IDs and scene types

A scene (or library entry) is addressed by a 32-bit id: `id = (type << 16) | index`.
IDs with `type >= 2` (id > 0x1ffff) are "libraries" (partial presets); types 0/1 are full "scenes".

| type | file name (printf) | location | contents | default name of a new entry |
|---|---|---|---|---|
| 0 | `scene_system_%02d.csv` | system | full scene (80 params) | - |
| 1 | `scene_user_%02d.csv` | user | full scene (78 params) | `User Scene` |
| 2 | `ch1_easy_lib_system_%02d.csv` | system | CH1 simple-mode preset (CH1 strip + reverb) | - |
| 3 | `ch1_easy_lib_user_%02d.csv` | user | same keys as 2 | `CH1 easy libray` (sic) |
| 4 | `ch1_detail_lib_system_%02d.csv` | system | CH1 strip (fxSend, pan, HPF, comp, EQ) | - |
| 5 | `ch1_detail_lib_user_%02d.csv` | user | same keys as 4 | `CH1 detail library` |
| 6 | `ch2_easy_lib_system_%02d.csv` | system | CH2 strip + amp | - |
| 7 | `ch2_easy_lib_user_%02d.csv` | user | same keys as 6 | `CH2 easy libray` (sic) |
| 8 | `ch2_detail_lib_system_%02d.csv` | system | CH2 strip + amp | - |
| 9 | `ch2_detail_lib_user_%02d.csv` | user | same keys as 8 | `CH2 detail library` |
| 10 | `rev_easy_lib_system_%02d.csv` | system | reverb + Effect1.On/Effect2.On | - |
| 11 | `rev_detail_lib_system_%02d.csv` | system | reverb | - |
| 12 | `rev_detail_lib_user_%02d.csv` | user | same keys as 11 | `Rev detail library` |

(format table `0x102CD6810`, attribute table `0x102B8AA50` 0 = system / 1 = user [static]; default names and key
sets dumped from `SceneDataFactory` [dyn].) The exact key list per type is `SCENE_TYPE_KEYS` in
`reference/params.py` and the "scene types" column of the master table. Every type additionally has the two
non-parameter keys `Category` and `ModelBitmap`, and the name column.

- **System directory**: the Qt resource path `:/preset` (compiled into the binary; copies in `data/presets/`).
- **User directory**: `QStandardPaths::writableLocation(AppDataLocation)` =
  `~/Library/Application Support/Yamaha/AGController` on macOS; created with `mkpath` at start-up.

### 4.2 The scene cache (`CAGDSPCONNECTION::cacheSceneDataFile`) [static]

At start-up the app creates one `SceneDataFile` object per **slot** and tries to load it. The slot counts are fixed
(table `0x102B6AF20`), and only six scene types are processed (skip mask `0x16e8`):

| type | slots (index) | scene ids | meaning |
|---|---|---|---|
| 0 | 1 (0) | `0x00000` | factory default scene |
| 1 | 10 (0..9) | `0x10000`..`0x10009` | user scenes; **index 0 is reserved for the "current scene"** (auto-saved state) |
| 2 | 18 (0..17) | `0x20000`..`0x20011` | CH1 simple-mode presets |
| 4 | 21 (0..20) | `0x40000`..`0x40014` | CH1 detail presets |
| 8 | 26 (0..25) | `0x80000`..`0x80019` | CH2 detail presets |
| 11 | 4 (0..3) | `0xb0000`..`0xb0003` | reverb detail presets |

Types 3, 5, 6, 7, 9, 10, 12 have a slot count of 0: **no user library files and no `ch2_easy` / `rev_easy` files
exist in this version** (the file-name patterns and key sets are present in the binary but unused; the resource
bundle contains no such files).

For each slot: path = system or user directory by the type's attribute, file name = `sprintf(pattern, index)` +
`.` + `csv`, then `load()`. The object is inserted into the map **whether or not the load succeeded**; an
unloaded object is an *empty slot* (this is how free user-scene slots are found).

So the complete set of files the app ever touches is: the 70 factory resources and
`<user dir>/scene_user_00.csv` .. `scene_user_09.csv`.

### 4.3 In-memory objects

- `SceneData`: `name` (std::string), `category` (int, default 0), `modelBitmap` (uint, default 0xffffffff),
  `std::map<std::string, YVariant>` of parameters, `attribute` (system/user).
  `setParameter(key, v)` fails (`0x80000000`) for a key that the scene type does not contain; the key set is fixed
  by `SceneDataFactory` when the object is created.
- `SceneDataFile`: directory path, file name, `SceneData*`, `loaded` flag. The constructor of user types 7 and 9
  (CH2 libraries) presets `ModelBitmap = 6`.
- `CAGDSPCONNECTION` owns `std::map<uint sceneId, SceneDataFile*>`, the scene observer list, the library observer
  list and the three "edited" flags (parameter-model.md section 2.3).

### 4.4 CSV file format

A scene file is a CSV text file with **exactly two rows**: a header row of column keys and one data row.

```
;Name,Category,ModelBitmap,Rev.Density,Rev.Diffusion,...
Hall,1,31,4,10,...
```

#### Parser (`CSVSheet`, source name `../rascal/readCSV.cpp`) [dyn: 43 probe files through the original parser, reproduced by `params.parse_csv`]

- The whole file is read as bytes (a file of size 0 or > 2 GB gives an empty 0 x 0 sheet). No BOM handling, no encoding conversion (text is kept as raw bytes; the app treats names as UTF-8).
- Cell separators: `,` ends a cell, `\n` ends a cell and the row. A `\r` directly before the `\n` is dropped; any other `\r` is ordinary text.
- A cell whose **first byte** is `"` is quoted: its text runs to the first `"` that is followed by `,`, `\n`, end of file, or `\r` (after a closing quote a lone `\r` acts like a cell separator, `\r\n` like a row end). `""` inside is one literal `"`. A `"` followed by anything else is kept literally (so `"My, "name" z"` reads as `My, "name" z`). A missing closing quote swallows the rest of the file. A `"` that is not the first byte of the cell is ordinary text. No whitespace trimming anywhere.
- If the file does not end with `\n`, the last row gets **one extra empty cell** (quirk).
- Column count = longest row; short rows are padded with empty cells. An empty trailing line counts as a row (so a file ending in `\n\n` has 3 rows and is rejected by the scene loader).
- Every cell keeps its text and `value = strtod(text)` (leading blanks skipped, parse stops at the first bad character, `0x..`, `inf`, `nan`, exponents accepted, unparsable -> 0).

#### Writer (`CSVSheet::save`) [dyn]

- `open(path, O_WRONLY|O_CREAT|O_TRUNC, 0600)`; rows end with `\n` (LF only), cells are joined with `,`, no trailing comma.
- Text cells (header keys, the name) are written raw; a text containing `,` is wrapped in `"`...`"` **without doubling inner quotes**.
- Numeric cells are written with `printf("%.3f")`. Unset cells are empty.

#### Scene semantics on load (`SceneDataFile::load`) [dyn: all 70 factory files + probes]

1. Path = `<dir>/<filename>`. A 0 x 0 sheet logs `file not found [path]!`; any row count other than 2 logs `invalid file format(number of rows = N, file)`. Both return error `0x80000000` and leave the object unloaded.
2. Column 0: if the header text is exactly `;Name`, the data cell text becomes the scene name (otherwise the name keeps its default).
3. Every other column, by exact (case-sensitive, untrimmed) header text:
   - `Category` -> `category = (unsigned)trunc(value)`
   - `ModelBitmap` -> `modelBitmap = (unsigned)trunc(value)`
   - anything else -> parameter `key = (float)(value * 1000.0)`; keys that the scene type does not contain are logged (`fail to regist param[col] = [key, value]`) and ignored.
4. Keys of the type that are absent from the file stay **unset**; an empty cell is the number 0.
5. Column order is free. The loader is a no-op if the object is already loaded.

#### Scene semantics on save (`SceneDataFile::save`) [dyn]

- Header: `;Name` followed by **all keys of the scene type in byte-wise ascending order** (it is a `std::map<std::string>`; uppercase sorts before lowercase, e.g. `Rev.HPF CUT` < `Rev.HighDump`), `Category` and `ModelBitmap` included at their sorted position.
- Data row: the name (text), then for each key:
  - `Category` -> `"%.3f"` of the category (`3` -> `3.000`);
  - every other key, **including `ModelBitmap`** -> `"%.3f"` of `storedInt / 1000.0`; empty if the key is unset.
- Consequences (original behaviour, keep or fix deliberately):
  - A set `ModelBitmap` of 6 is written as `0.006` and reads back as **0** (truncation). Only user CH2 libraries (types 7, 9) ever have it set (to 6); for all other user files the cell is empty and the bitmap stays at the default 0xffffffff after a reload.
  - A file written by the app always has LF line ends and a trailing newline, so it re-loads cleanly.

Example written by the original app: `data/example_user_scene_user_00.csv` (81 columns, mode 0600).

### 4.5 Operations on the cache (`CAGDSPCONNECTION::agdsp_*`) [static unless noted]

Observers: scene observers (`ISceneDataFileListObserver`: `onSceneChanged, onSceneLoaded, onSceneSaved,
onSceneAdded, onSceneRemoved`) are notified for ids <= 0x1ffff, library observers (`ILibraryDataFileListObserver`:
`onLibraryChanged, onLibraryLoaded, onLibrarySaved, onLibraryAdded, onLibraryRemoved, onLibraryStateChanged`) for
ids >= 0x20000. Each callback gets the scene id (or the library type for `onLibraryStateChanged`).

| Call | Behaviour |
|---|---|
| `agdsp_loadScene(id, syncAll)` | Slot missing or `load()` fails -> -1. Else, under the DB lock, for every parameter id 1..81 that has a CSV key: if the scene has the key **and it is set**, `DB.setValue(id, (int)trunc(float), mask 3)`; unset/absent keys leave the DB value untouched. Then `syncAllRequest()` if `syncAll` else `syncRequest()`. Clears the edited flag of the loaded type: types 2/4 -> ch1, 6/8 -> ch2, 10/11 -> reverb. Notifies `onLibraryLoaded(id)` or `onSceneLoaded(id)`. |
| `agdsp_saveScene(id)` | Slot missing -> -1. For every parameter id with a key: `scene.setParameter(key, int DB value)` (keys the type lacks are logged and skipped), then `file.save()`; notifies `onSceneSaved` / `onLibrarySaved`. Does not touch the edited flags. |
| `agdsp_saveScene(type, &newId)` | "Save as new": walks the map in ascending id order and takes the **first slot of that type that is not loaded and is not `0x10000`**; none -> -1. Fills it from the DB as above, saves the file, returns its id in `newId`, notifies `onSceneAdded` / `onLibraryAdded`. With the slot table above this only ever succeeds for type 1 (ids `0x10001`..`0x10009`, i.e. at most **9 user scenes**). |
| `agdsp_deleteScene(id)` | Refused for `0x10000`, for unknown ids, for slots that are not loaded and for system (non-user) slots. Else `unload()` (slot becomes empty), `QFile::remove(path)`, notify `onSceneRemoved` / `onLibraryRemoved`. |
| `agdsp_setSecenName(id, name)` (sic) | Requires a loaded user slot. Sets the in-memory scene name, then notifies `onSceneChanged` / `onLibraryChanged`. It does not write the file by itself. |
| `agdsp_sceneDataList(type, &out, modelMask)` | `out` = all slots of `type` that are loaded, are not `0x10000`, and (if `modelMask != 0`) have `modelBitmap & modelMask != 0`. Type > 12 -> -1. |
| `agdsp_emptySceneDataList(type, &out)` | `out` = all slots of `type` that are **not** loaded and are not `0x10000`. |
| `agdsp_isLibraryModified(type)` | types 2, 4 -> ch1 edited flag; 6, 8 -> ch2 edited flag; 10, 11 -> reverb edited flag; anything else -> false. |
| `agdsp_sceneDataDateTime(id, &dt)` | `QFileInfo(path).birthTime()` of the slot file (file creation time); invalid -> error `0x80000000`. |

The edited flags are set by any parameter write whose key belongs to the CH1 detail / CH2 detail / reverb detail
key set (parameter-model.md 2.3) and are cleared only by loading a library of the matching family. Loading a full
scene (types 0/1) does not clear them.

### 4.6 Start-up and shutdown [static]

`CGRascalApp::onInitialize()`:

1. `eqLimit_Initialize()`.
2. `CAGDSPCONNECTION::initialize()`:
   1. `cacheSceneDataFile()` (4.2);
   2. `agdsp_loadScene(0x10000, syncAll = true)` - the *current scene* `scene_user_00.csv`; on success logs `current scene has been loaded.`;
   3. on failure logs `current scene hasn't been found.` and loads the factory default `agdsp_loadScene(0x00000, true)` (`default scene has been loaded instead of current scene.`); if that fails too: error `0x80000000`, `fail to initialize patameters`;
   4. creates the sync thread, issues the device connect request and a `syncRequest()` (device-protocol part).

`CGRascalApp::onFinalize()`: `agdsp_saveScene(0x10000)` (writes the complete current state to
`scene_user_00.csv`), then tears the connection down. So the app always restarts with the last state, including
all 78 user-scene parameters; `FootSwitchFunction` (id 81) and `Ch1/Ch2OutputLevel` (78/79) are not persisted.

`CGRascalApp::onLoadScene` / `onSaveScene` are empty stubs returning true.

Because the first-run file does not exist, the very first start loads `scene_system_00.csv`; that file has
empty `Ch1OutputLevel` / `Ch2OutputLevel` cells (-> 0).

### 4.7 Model identification (`AGProductInfo`, `PresetList::toModelID`)

`AGProductInfo` (QML singleton) owns five `AGProduct` objects [mem]:

| QML property | `PresetList.ModelID` | `modelName` | `midiPortName` | ModelBitmap bit |
|---|---|---|---|---|
| `AG01` | `AG01` = 0 | `Yamaha AG01` | `AG01` | 1 |
| `AG03mk2` | `AG03MK2` = 1 | `Yamaha AG03MK2` | `AG03MK2` | 2 |
| `AG06mk2` | `AG06MK2` = 2 | `Yamaha AG06MK2` | `AG06MK2` | 4 |
| `AG03` | `AG03` = 3 | `AG03` | `AG03` | 8 |
| `AG06` | `AG06` = 4 | `AG06` | `AG06` | 16 |

- `PresetList::toModelID(name, &id)`: exact string comparison of `name` with the five `modelName` values, in the order above; returns false when none matches. [static]
- `PresetList::isValidModelID(i)` = `0 <= i < 5` (`ModelIDMax` = 5). [static]
- A preset is offered for a model when `modelBitmap & (1 << modelID) != 0`. [static]
- `AGProductInfo.convertToShortModelName(s)`: removes every `Yamaha` and every `MK2` from `s` and trims white space (`Yamaha AG03MK2` -> `AG03`). [static]

### 4.8 `PresetList` (QML type) [static]

Properties: `modelID` (default `AG06MK2` = 2), `dataType` (default `DummyPreset` = 0), `elements`
(`QList<QObject*>` of `PresetElement`), `ch1Edited`, `ch2Edited`, `reverbEdited` (default false), each with a
`...Changed` signal. Enums `ModelID`, `DataType`, `ChCategoryType`, `RevCategoryType` as listed in 4.10.

`dataType` selects a (system type, user type) pair (table `0x102bae1f0`):

| DataType | system scene type | user scene type |
|---|---|---|
| `DummyPreset` 0 | 0 | 0 |
| `Ch1SimpleModePreset` 1 | 2 | 3 |
| `Ch1DetailModePreset` 2 | 4 | 5 |
| `Ch2SimpleModePreset` 3 | 6 | 7 |
| `Ch2DetailModePreset` 4 | 8 | 9 |
| `ReverbSimpleModePreset` 5 | 10 | 12 |
| `ReverbDetailModePreset` 6 | 11 | 12 |

- `setDataType(t)` (only when changed): store the pair, `initialize()`, build the list, emit `elementsChanged`, `dataTypeChanged`.
- `initialize()`: registers as library observer and device observer. Then, if the user type is 5, 9 or 12 and `agdsp_emptySceneDataList(userType)` is non-empty, it creates a user entry named `User Setting` from the current state (`agdsp_saveScene(userType, &id)`, `agdsp_setSecenName(id, "User Setting")`, `agdsp_saveScene(id)`). With the slot table of 4.2 this never happens (user library types have no slots).
- `setModelID(m)` (only when `m <= 4` and changed): store, delete all elements, emit `elementsChanged`, rebuild, emit `elementsChanged` twice more. `modelIDChanged` is **not** emitted by the setter.
- List building = `addElement(systemType)` then `addElement(userType)`. `addElement(type)` takes
  `agdsp_sceneDataList(type, modelMask = 1 << modelID)` in ascending scene-id order and appends one `PresetElement` per entry:

  | PresetElement property | value |
  |---|---|
  | `uid` | `QVariant(uint sceneId)` |
  | `labelName` | scene name (UTF-8) |
  | `category` | 7 (`User`) for scene types 5 and 9; 4 (`User`) for type 12; otherwise the file's `Category` |
  | `upperTitle` | `labelName.split("/")[0]` |
  | `lowerTitle` | `labelName.split("/")[1]` if there are at least two parts, else `""` (a third part is dropped: `Voice High/Speech/Dynamic` -> `Voice High`, `Speech`) |

  Because filtered entries are skipped, **the list index is not the file index** for models whose bitmap hides entries (e.g. AG01 sees 7 CH1 detail presets: file indices 2, 3, 8, 9, 14, 15, 20 as list indices 0..6).
- `recall(index)`: `agdsp_loadScene(elements[index].uid, syncAll = false)`; out-of-range index is ignored.
- `store(index, labelName = "")`: `agdsp_saveScene(elements[index].uid)`; `labelName` is ignored. For a factory entry the file write fails silently (resource path) but the cached in-memory preset is overwritten until the app restarts. No QML file of 1.0.2 calls `store`.
- Observer callbacks: `onLibraryChanged(id)` rebuilds the list (as `setModelID`). `onLibraryLoaded(id)`: by scene type `id >> 16`: 4 -> `ch1Edited = false`, 8 -> `ch2Edited = false`, 11 -> `reverbEdited = false` (signal only on change). `onLibraryStateChanged(type)`: 4 / 8 / 11 -> the matching flag becomes true. `onLibrarySaved/Added/Removed`, `onInitialized`, `onDeviceRemoved`, `onHashMismatched` do nothing.
  Note that the PresetList flags react only to types 4, 8, 11: recalling a simple-mode preset (type 2) clears the connection-level flag (4.5) but not `PresetList.ch1Edited`.
- `onDeviceAdded(device)`: `toModelID(device.modelName())`; on success sets `modelID` directly and rebuilds the list; otherwise logs and keeps the list.

### 4.9 `DetailModePresetData` / `DetailModePresetUnitData` (QML singleton) [static]

`DetailModePresetData` has three constant members: `channel1` (`Ch1DetailModePreset`), `channel2`
(`Ch2DetailModePreset`), `reverb` (`ReverbDetailModePreset`), each a `DetailModePresetUnitData` that embeds its own
`PresetList`.

`DetailModePresetUnitData` properties: `currentPresetModelID` (RW), `currentPresetIndex` (RW, starts at 0),
`currentPresetTitle` (RO), `currentPresetImageSource` (RO); invokable `oneLinePresetTitle(int index)`.

- `currentPresetIndex` is **pure UI state**: setting it only updates title and image; it does not load anything
  (QML calls `PresetList.recall(index)` separately, see ui-detail-mode.md).
- `oneLinePresetTitle(i)`: `""` if `i` is out of range; else with the element's titles:
  `upper + " / " + lower` when both are non-empty, otherwise `upper + lower`.
- `currentPresetTitle` = `oneLinePresetTitle(currentPresetIndex)`; `currentPresetImageSource` = image of the current element's category (below). Both are refreshed when the index, the model or the list changes.
- Model follow-up: on `ConnectionWatcher` connection changes, all three units get
  `modelID = AG01` if `connectedAG01`, else `AG03MK2` if `connectedAG03`, else `AG06MK2` if `connectedAG06`; unchanged if nothing is connected.

Category -> icon (`DetailModePresetData.channelImageSource(category)` / `reverbImageSource(category)`, and
`updateCurrentPresetImageSource`); a category outside the table hits an `assert` in the original (process abort), so a re-implementation should treat it as a programming error or fall back to the default icon:

| ChCategoryType | image |   | RevCategoryType | image |
|---|---|---|---|---|
| 0 `None` | `qrc:/image/icon_ch_default_navy.svg` | | 0 `None` | `qrc:/image/icon_rev_default_navy.svg` |
| 1 `DinamicMic` (sic) | `qrc:/image/icon_dynamic_navy.svg` | | 1 `Hall` | `qrc:/image/icon_hall_navy.svg` |
| 2 `CondenserMic` | `qrc:/image/icon_condencer_navy.svg` (sic) | | 2 `Stage` | `qrc:/image/icon_stage_navy.svg` |
| 3 `Headset` | `qrc:/image/icon_headset_navy.svg` | | 3 `Room` | `qrc:/image/icon_room_navy.svg` |
| 4 `EGuitar` | `qrc:/image/icon_EG_navy.svg` | | 4 `User` | `qrc:/image/icon_user_navy.svg` |
| 5 `AGuitar` | `qrc:/image/icon_AG_navy.svg` | | | |
| 6 `EBass` | `qrc:/image/icon_EB_navy.svg` | | | |
| 7 `User` | `qrc:/image/icon_user_navy.svg` | | | |

Channel units (data types 2, 4) use the channel table, the reverb unit (data type 6) the reverb table.

### 4.10 `SimpleModePresetData.recall(vocal, microphone, content)` (QML singleton, `0x10001c2c0`) [static]

Enums: `VocalPitch { VocalPitchLow = 0, VocalPitchMiddle = 1, VocalPitchHigh = 2 }`,
`MicrophoneType { MicrophoneTypeDynamic = 0, MicrophoneTypeCondenser = 1, MicrophoneTypeHeadset = 2 }`,
`ContentType { ContentTypeSpeech = 0, ContentTypeSing = 1 }`.

The singleton embeds a `PresetList` with `dataType = Ch1SimpleModePreset` (scene type 2) and the default
`modelID` (see open questions). `recall` walks that list from index 0:

1. `parts = labelName.split("/")`; the original asserts `parts.length() == 3`.
2. `parts[0]`: `"Voice High"` -> 2, `"Voice Middle"` -> 1, `"Voice Low"` -> 0 (case-sensitive; anything else asserts).
3. `parts[2]`: `"Dynamic"` -> 0, `"Condenser"` -> 1, `"Headset"` -> 2.
4. `parts[1]`: `"Speech"` -> 0, `"Sing"` -> 1.
5. The first element whose triple equals `(vocal, microphone, content)` is recalled with `PresetList.recall(index)`
   = `agdsp_loadScene(uid, false)`, and the search stops. If no element matches, nothing happens.

What a successful recall writes: every key present in the `ch1_easy_lib_system_NN.csv` file - `FXSend1`,
`Effect1.On`, `Pan1`, `HPF1.On/Frequency`, `Comp1.*` (6), `EQ1.On`, `EQ1.<band>.Type/Freq/Gain/Q` (16), the ten
`Rev.*` parameters `RevTime .. F/B Level`, `Rev.Dry/Wet`, `CompEQ.On` (42 keys = parameter ids 1..27, 55..64, 75,
76, 80) - with dirty mask 3, followed by `syncRequest()`, clearing of the connection-level CH1 edited flag and
`onLibraryLoaded(id)` (which makes every `YQParameterAccessor` emit `recalled()`). CH2, amp, `Rev.OutputLevel`
and `Effect2.On` are untouched.

The QML caller (`view/simple/SimpleModeView.qml`) additionally sets
`DetailModePresetData.channel1.currentPresetIndex` to the list index of the equivalent CH1 detail preset
(same order: High/Middle/Low x Dynamic/Condenser/Headset x Speech/Sing = 0..17; condenser-only 0..5 for AG01).

### 4.11 `ConsoleFileListModel` (user scenes) [static]

A `QAbstractListModel` over `agdsp_sceneDataList(type 1, modelMask 0)` - i.e. the loaded user scenes
`0x10001`..`0x10009` (never the current-scene slot). Roles: `uid` (257, uint scene id), `labelName` (258, scene name),
`dateTime` (259, file creation time formatted `yyyy/MM/dd hh:mm`).

| Invokable | Behaviour |
|---|---|
| `save(int row)` | `agdsp_saveScene(uid(row))`: overwrite that scene with the current state |
| `save(QString name)` / `save()` | `agdsp_saveScene(type 1, &id)` (first free slot), `agdsp_setSecenName(id, name)`, `agdsp_saveScene(id)` (second write persists the name) |
| `load(int row)` | `agdsp_loadScene(uid(row), syncAll = false)` |
| `rename(QString name, int row)` | `agdsp_setSecenName(uid, name)` then `agdsp_saveScene(uid)` - note that this second call also **overwrites the scene's parameters with the current state** |
| `remove(int row)` | `agdsp_deleteScene(uid(row))` |

The model follows `onSceneChanged / Added / Removed`. It is used by `view/menu/consolefile/ConsoleFileView.qml`
(the "Console Files" screen, first row of the menu) — see `ui-shell-and-menu.md` for the UI flow.
(Correction: an earlier draft of this section said no QML referenced it; that was wrong.)

## 5. Factory preset files

All files are Qt resources under `:/preset/` (copies in `data/presets/`), LF line ends, exactly two rows.
Loaded through the original loader in the harness [dyn]; "models" decodes ModelBitmap (bit = `1 << PresetList.ModelID`:
1 AG01, 2 AG03MK2, 4 AG06MK2, 8 AG03, 16 AG06). Category names are the `PresetList.ChCategoryType` /
`RevCategoryType` enum keys (spelling as in the binary).

| File | type | index | Name | Category | ModelBitmap | models |
|---|---|---|---|---|---|---|
| `ch1_detail_lib_system_00.csv` | 4 | 0 | Voice High/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_01.csv` | 4 | 1 | Voice High/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_02.csv` | 4 | 2 | Voice High/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_03.csv` | 4 | 3 | Voice High/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_04.csv` | 4 | 4 | Voice High/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_05.csv` | 4 | 5 | Voice High/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_06.csv` | 4 | 6 | Voice Middle/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_07.csv` | 4 | 7 | Voice Middle/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_08.csv` | 4 | 8 | Voice Middle/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_09.csv` | 4 | 9 | Voice Middle/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_10.csv` | 4 | 10 | Voice Middle/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_11.csv` | 4 | 11 | Voice Middle/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_12.csv` | 4 | 12 | Voice Low/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_13.csv` | 4 | 13 | Voice Low/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_14.csv` | 4 | 14 | Voice Low/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_15.csv` | 4 | 15 | Voice Low/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_16.csv` | 4 | 16 | Voice Low/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_17.csv` | 4 | 17 | Voice Low/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_18.csv` | 4 | 18 | Acoustic/Instruments/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_19.csv` | 4 | 19 | Acoustic/Instruments/Condenser | 2 (CondenserMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_detail_lib_system_20.csv` | 4 | 20 | Default | 0 (None) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_00.csv` | 2 | 0 | Voice High/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_01.csv` | 2 | 1 | Voice High/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_02.csv` | 2 | 2 | Voice High/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_03.csv` | 2 | 3 | Voice High/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_04.csv` | 2 | 4 | Voice High/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_05.csv` | 2 | 5 | Voice High/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_06.csv` | 2 | 6 | Voice Middle/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_07.csv` | 2 | 7 | Voice Middle/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_08.csv` | 2 | 8 | Voice Middle/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_09.csv` | 2 | 9 | Voice Middle/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_10.csv` | 2 | 10 | Voice Middle/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_11.csv` | 2 | 11 | Voice Middle/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_12.csv` | 2 | 12 | Voice Low/Speech/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_13.csv` | 2 | 13 | Voice Low/Sing/Dynamic | 1 (DinamicMic) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_14.csv` | 2 | 14 | Voice Low/Speech/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_15.csv` | 2 | 15 | Voice Low/Sing/Condenser | 2 (CondenserMic) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_16.csv` | 2 | 16 | Voice Low/Speech/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch1_easy_lib_system_17.csv` | 2 | 17 | Voice Low/Sing/Headset | 3 (Headset) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_00.csv` | 8 | 0 | E. Guitar/Clean | 4 (EGuitar) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_01.csv` | 8 | 1 | E. Guitar/Crunch | 4 (EGuitar) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_02.csv` | 8 | 2 | E. Guitar/Distortion | 4 (EGuitar) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_03.csv` | 8 | 3 | A. Guitar | 5 (AGuitar) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_04.csv` | 8 | 4 | E. Bass: | 6 (EBass) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `ch2_detail_lib_system_05.csv` | 8 | 5 | Acoustic/Instruments/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_06.csv` | 8 | 6 | Acoustic/Instruments/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_07.csv` | 8 | 7 | Voice High/Speech/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_08.csv` | 8 | 8 | Voice High/Sing/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_09.csv` | 8 | 9 | Voice High/Speech/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_10.csv` | 8 | 10 | Voice High/Sing/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_11.csv` | 8 | 11 | Voice High/Speech/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_12.csv` | 8 | 12 | Voice High/Sing/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_13.csv` | 8 | 13 | Voice Middle/Speech/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_14.csv` | 8 | 14 | Voice Middle/Sing/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_15.csv` | 8 | 15 | Voice Middle/Speech/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_16.csv` | 8 | 16 | Voice Middle/Sing/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_17.csv` | 8 | 17 | Voice Middle/Speech/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_18.csv` | 8 | 18 | Voice Middle/Sing/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_19.csv` | 8 | 19 | Voice Low/Speech/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_20.csv` | 8 | 20 | Voice Low/Sing/Dynamic | 1 (DinamicMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_21.csv` | 8 | 21 | Voice Low/Speech/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_22.csv` | 8 | 22 | Voice Low/Sing/Condenser | 2 (CondenserMic) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_23.csv` | 8 | 23 | Voice Low/Speech/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_24.csv` | 8 | 24 | Voice Low/Sing/Headset | 3 (Headset) | 20 | AG06MK2+AG06 |
| `ch2_detail_lib_system_25.csv` | 8 | 25 | Default | 0 (None) | 30 | AG03MK2+AG06MK2+AG03+AG06 |
| `rev_detail_lib_system_00.csv` | 11 | 0 | Default | 0 (None) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `rev_detail_lib_system_01.csv` | 11 | 1 | Hall | 1 (Hall) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `rev_detail_lib_system_02.csv` | 11 | 2 | Room | 3 (Room) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `rev_detail_lib_system_03.csv` | 11 | 3 | Stage | 2 (Stage) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |
| `scene_system_00.csv` | 0 | 0 | DEFAULT | 0 (-) | 31 | AG01+AG03MK2+AG06MK2+AG03+AG06 |

Observations:

- Types 2 and 4 hold the same 18 voice presets in the same order (index i of `ch1_easy` corresponds to index i of
  `ch1_detail`); type 4 adds 18, 19 (instrument mics) and 20 (`Default`). The type-2 files additionally carry the
  reverb block, `CompEQ.On` and `Effect1.On`.
- AG01 (bit 0) only gets the condenser-microphone voice presets, the three defaults and all reverbs.
- CH2 presets 5..24 (microphone presets on channel 2) are for the AG06 family only (bitmap 20 = AG06MK2 + AG06).
- `ch2_detail_lib_system_04.csv` is really named `E. Bass:` (with the trailing colon).
- Not every file contains every key of its type. Absent keys are **not reset** when the preset is recalled:

| type | file indices | keys absent from the file (left untouched on recall) |
|---|---|---|
| 4 | 18-19 | `FXSend1`, `Pan1` |
| 8 | 7-24 | Amp.* (all 8 except Amp.On) |
| 8 | 3-4 | `EQ2.High.Q`, `FXSend2`, `Pan2`, Amp.* (all 8 except Amp.On) |
| 8 | 5-6, 25 | `FXSend2`, `Pan2`, Amp.* (all 8 except Amp.On) |
| 8 | 0-2 | `FXSend2`, `Pan2` |

  (e.g. recalling a CH2 microphone preset leaves the amp-simulator settings other than `Amp.On` as they were.)
- `scene_system_00.csv` (`DEFAULT`) contains all 80 columns; `Ch1OutputLevel` and `Ch2OutputLevel` are empty (= 0).
  Its values are the "scene_system_00" column of the master table in parameter-model.md.

## Verification status

| Topic | How verified |
|---|---|
| CSV parser (`CSVSheet`) incl. quoting / CRLF / EOF quirks | **dynamic**: 43 probe files, cell-by-cell |
| `SceneDataFile::load` (name, Category, ModelBitmap, x1000 float conversion, unknown / missing keys, row-count check) | **dynamic**: all 70 factory files + 12 probes |
| `SceneDataFile::save` (column order, `%.3f`, name quoting, ModelBitmap / 1000) | **dynamic**: 10 generated files; plus one file written by the real app (`data/example_user_scene_user_00.csv`) |
| Factory preset table (name, category, bitmap, absent keys) | **dynamic** (original loader) |
| `AGProductInfo` strings | read from process memory |
| File-name patterns, slot counts, scene-type attributes, default names | static tables (+ dynamic for default names / key sets) |
| Cache, load / save / delete / rename semantics, start-up restore, edited flags | static only |
| `PresetList`, `PresetElement`, `DetailModePreset*`, `SimpleModePresetData::recall`, `ConsoleFileListModel` | static only (name-matching rule cross-checked against the 18 factory names and the bind table in `SimpleModeView.qml`) |

## Open questions

- **Default `modelID` of the `SimpleModePresetData` list.** Its embedded `PresetList` starts with `modelID = AG06MK2` (constructor default); it changes through `PresetList::onDeviceAdded` when a device with a known model name appears. Whether demo mode (no device) also changes it was not traced (ConnectionWatcher / DeviceManager belong to the device part). With `AG06MK2` all 18 simple presets are visible.
- **`save()` without arguments** of `ConsoleFileListModel`: assumed to be the default-argument form of `save(QString)`; the default name value was not read. (Unused by QML.)
- `DetailModePresetUnitData` setter details (exact signal order, behaviour for an index beyond the list) were read only at call level.
- `agdsp_saveScene` on a system slot: the claim that the resource-path write fails silently is from the code path (`open()` on a `:/preset/...` path), not executed.
- Everything in 4.5-4.11 is static analysis (these classes need the running Qt object graph / device). File parsing, saving, the factory table and the model-name strings were verified dynamically.
- The original writes `ModelBitmap` as `bitmap / 1000` and reads it back truncated (4.4). A re-implementation that adds user libraries should decide whether to keep file compatibility or fix it.

# Session logic: SyncThread, parameter DB, connection facade

Scope: WHEN things are sent and how the non-DSP backend behaves. Byte formats of frames/commands are in
`protocol-wire.md`; payload contents of each `sync*` function are in the DSP parts; scene/preset files are in
`presets-and-scenes.md`. Addresses are VM addresses in AGController 1.0.2 (x86_64).

Evidence tags: **[S]** read statically from the disassembly, **[D]** verified by calling the original function through
the Rosetta harness, **[U]** unverified / inferred.

---------------------------------------------------------------------------------------------------------------------

## 1. Objects and ownership

```
CGRascalApp (singleton, app lifecycle)            0x100050600..
  └─ CAGDSPCONNECTION (singleton facade)          0x10004cd70..      "../rascal/RascalAppIF.cpp"
       ├─ RASCAL::RascalParameterDB (singleton)   0x1000667f0..      value store + dirty bits + hash
       ├─ scene/library caches + observer lists   (see presets-and-scenes.md)
       └─ RASCAL::SyncThread (QThread, 0x9e8 B)   0x10006bf00..      "../rascal/syncThread.cpp"
            ├─ RASCAL::MeterPool (singleton)
            └─ list<IConnectionStateObserver*>    → DeviceManager (see app-services.md)
```

`CGRascalApp::onInitialize()` (0x100050640) [S]: `eqLimit_Initialize()`; `CAGDSPCONNECTION::getInstance()->initialize()`;
returns true.
`CGRascalApp::onFinalize()` (0x100050660) [S]: `agdsp_saveScene(0x10000)` (persist the *current scene*, id 0x10000), then
`CAGDSPCONNECTION::finalize()`.
`onLoadScene(uint)` / `onSaveScene(uint)` are empty and return true.

`CGRascalApp::agdsp_setParameter(id, value)` (0x1000506b0) [S] — the entry used by the UI model bridge:

```
noSync = this->byte[0]                      # first byte of the CGRascalApp object ("suspend TX" flag) [U: writer not traced]
if id == 75 (CompEQ.On):
    return CAGDSPCONNECTION.agdsp_setParameter(75, value, noSync)        # always forwarded, even if unchanged
cur = CAGDSPCONNECTION.agdsp_getParameter(id)       # error → return it
if cur == value: return 0                           # no-op, nothing marked dirty, no notification
r = CAGDSPCONNECTION.agdsp_setParameter(id, value, noSync)
RascalModelBridge::instance()->notifyParamChanged(id, value)
return r
```
`CGRascalApp::agdsp_getParameter` simply forwards.

---------------------------------------------------------------------------------------------------------------------

## 2. RASCAL::RascalParameterDB (0x1000667f0 – 0x100066bc7)

Singleton with static storage (`getInstance` 0x100066870). Layout [S]:

| offset | content |
|---|---|
| +0x000 | `std::mutex` (0x40 bytes) |
| +0x040 | `int32 value[82]`  — indexed directly by parameter id 0..81 |
| +0x188 | `uint32 dirty[82]` — one bit mask per parameter id |

* `initialize()` = `bzero(this+0x40, 0x290)` (values + dirty). **It is never called** in this binary (no call site); the
  static storage is zero anyway. `finalize()` is empty. [S]
* Valid ids for `setValue/value/setDirty` and the `WithLock` variants: **1..81** (`id-1 <= 0x50`), otherwise they return
  0x80000000. `CAGDSPCONNECTION::agdsp_get/setParameter` accept 0..81 (`id > 0x51` → 0xFFFF8005) so id 0 passes the outer
  check and is rejected by the DB (set logs "failt to set param [%d]"; get returns 0 with value 0). [S]
* The third `unsigned` argument is a **dirty-bit mask**, not a bank:
  * `setValue(id, v, mask)`: if `value[id] != v` { `value[id] = v; dirty[id] |= mask` }. Unchanged value ⇒ nothing. [D]
  * `value(id, &out, mask)`: `out = value[id]; dirty[id] &= ~mask` (reading *consumes* those dirty bits). [D]
  * `setDirty(id, mask)`: `dirty[id] |= mask` (takes the lock itself). [D]
  * `isDirty(id, mask)`: `dirty[id] & mask != 0` (no range check, no lock). [D]
  * `isDirty(first, last, mask)`: true if any id in `[first..last]` has `dirty & mask`; false if `first > last`. [D]
  * `lock()/unlock()`: the mutex; `setValue/value/isDirty` do not lock, callers bracket them. `*WithLock` lock internally.
  * `dumpAllParam()` logs `"param[%d] = %d, %d"` (id, value, dirty) for id 1..80.
* Values are the app's integer representation (most are "×1000" fixed point, e.g. switch on = 1000); see the parameter
  parts.

### 2.1 Parameter ids (from `g_ppszColumnNameTbl` 0x102cdcdf0) [S]

| id | name | id | name | id | name |
|---|---|---|---|---|---|
| 0 | (Name – not a DB value, always 0) | 28 | FXSend2 | 55 | Rev.RevTime |
| 1 | FXSend1 | 29 | Pan2 | 56 | Rev.Diffusion |
| 2 | Pan1 | 30 | HPF2.On | 57 | Rev.HPF CUT |
| 3 | HPF1.On | 31 | HPF2.Frequency | 58 | Rev.LPF CUT |
| 4 | HPF1.Frequency | 32 | Comp2.On | 59 | Rev.RevDelay |
| 5 | Comp1.On | 33..37 | Comp2.Threshold, Ratio, Gain, Attack, Release | 60 | Rev.Density |
| 6..10 | Comp1.Threshold, Ratio, Gain, Attack, Release | 38 | EQ2.On | 61 | Rev.E/R balance |
| 11 | EQ1.On | 39..54 | EQ2.{Low,MidLow,MidHigh,High}.{Type,Freq,Gain,Q} | 62 | Rev.InitialDelay |
| 12..27 | EQ1.{Low,MidLow,MidHigh,High}.{Type,Freq,Gain,Q} | | | 63 | Rev.HighDump |
| | | | | 64 | Rev.F/B Level |
| | | | | 65 | Rev.OutputLevel |
| 66 | Amp.On | 67..74 | Amp.High, Gain, Master, Treble, Middle, Bass, Presence, OutputLevel | | |
| 75 | CompEQ.On | 76 | Effect1.On | 77 | Effect2.On |
| 78 | Ch1OutputLevel | 79 | Ch2OutputLevel | 80 | Rev.Dry/Wet |
| 81 | (no column name) foot-switch function | | | | |

### 2.2 Dirty-bit meaning (all call sites enumerated) [S]

| bit | set by | consumed by |
|---|---|---|
| 0x1 | scene load (`agdsp_loadScene` uses mask 3); status report when the hardware COMP/EQ switch changed (ids 5, 11, 3 with mask 5) | `sync*` (mask 9) → "send to device" |
| 0x2 | scene load (mask 3) | `agdsp_getParameter` (mask 6) — never tested anywhere |
| 0x4 | status report from the device (ids 76, 77, 66, 81 with mask 4; ids 5, 11, 3 with mask 5) | `agdsp_getParameter` (mask 6) — never tested anywhere |
| 0x8 | UI writes: `agdsp_setParameter`, `agdsp_setParameters` (mask 8); `setDirty(75, 8)` | `sync*` (mask 9; foot switch uses mask 8 only) → "send to device" |

So effectively: **bits 1|8 = "must be transmitted"**, bits 2|4 are vestigial "UI should refresh" markers (the UI is
actually refreshed through `RascalModelBridge::notifyParamChanged` and scene observers, not by polling these bits).
`agdsp_saveScene` and the meter handler read with mask 0 (consume nothing).

### 2.3 Configuration hash — `calculateHash(std::array<uchar,32>&)` (0x100066b00) [S + D]

```
lock; calculateMD3(this+0x40, 300, out); unlock
```
i.e. the hash input is the raw little-endian memory of `value[0..74]` (75 × int32 = **300 bytes**): four zero bytes for
the unused id 0, then parameter ids 1…74 in id order, each as a signed 32-bit little-endian integer.
**Not hashed:** ids 75–81 (CompEQ.On, Effect1.On, Effect2.On, Ch1OutputLevel, Ch2OutputLevel, Rev.Dry/Wet, foot-switch
function) and nothing else (no model name, no version, no dirty bits).

`calculateMD3(const void* p, size_t n, uchar out[32])` (0x10004fa00) is **not MD5** (the `ylib_MD5*` routines at
0x10002c430.. are not used by the hash; see §2.4). It is a 32-byte rotating byte-sum:

```python
def calculate_md3(data: bytes) -> bytes:
    out = bytearray(32)
    for i, b in enumerate(data):
        k = (13 * i) & 0xFFFFFFFF            # 32-bit counter, +13 per input byte
        x = b ^ 0xA5
        r = k & 7                            # rolb %cl → rotate count mod 8
        x = ((x << r) | (x >> (8 - r))) & 0xFF
        j = (k >> 3) & 0x1F
        out[j] = (out[j] + x) & 0xFF
    return bytes(out)
```
Empty input → 32 zero bytes. Reference implementation: `reference/session.py`; vectors: `reference/vectors/session.json`
(see §9 for what was verified against the original binary).

The 32-byte result is what `getHash` (cmd 0x2006) returns from the device and what `updateCurrnetHash` writes
(cmd 0x1006, 32-byte payload, followed by cmd 0x0008). The app never interprets it; it only compares for equality.

### 2.4 `ylib_MD5Init/Update/Final` (0x10002c430..) — unused by the session layer (no external callers found)

Present in the binary but not on the hash path of the session logic (`calculateHash` calls only `calculateMD3`).
Callers, if any, are listed in §9/§10.

---------------------------------------------------------------------------------------------------------------------

## 3. RASCAL::SyncThread

### 3.1 Object state (constructor 0x10006bf00) [S]

| offset | type | meaning | initial |
|---|---|---|---|
| +0x010 | int | **state**: 0 = disconnected, 3 = linked (handshake done, full sync still pending), 4 = connected/synchronised. (1, 2 never assigned) | 0 |
| +0x018 | `std::list<std::string>` | candidate MIDI port names (set by `connectRequest`) | empty |
| +0x030 | `std::string` | name from the list that matched (the connected port name); cleared on disconnect | "" |
| +0x048 | comm object* (0x20 B, `new(nothrow)`) | `[0]` int = 13-bit sequence counter; bytes `[4..10]` = last status bits 0..6, `[11]` = last foot-switch function byte | null |
| +0x050..0x78 | `std::deque<RascalRecvData>` | received responses queue | empty |
| +0x080 | `std::mutex` | protects the rx queue | |
| +0x0c0 | int | **notify-lost counter** (100 ms ticks since last 0x2041 report) | 0 |
| +0x0c8 | `std::mutex` | protects +0xc0 | |
| +0x108 | int | **request flags** (bit 0x01 sync, 0x02 quit, 0x04 connect, 0x08 disconnect, 0x10 response arrived, 0x20 sync-all) | 0 |
| +0x110 | `QMutex` | protects +0x108 and the name list | |
| +0x118 | `QSemaphore(0)` | wake-up for requests and responses | |
| +0x120 | int | **paramUpdateCounter** ("something changed on the device since the hash was last written") | 0 |
| +0x124 | bool | hash matched at connect (⇒ observers notified directly from `connect()`); cleared on disconnect | false |
| +0x125 | uchar[32] | current (locally computed) hash | |
| +0x145 | bool | **forceSyncAll** latch from `connectRequest(…, force, …)` | false |
| +0x148 | `std::mutex` | protects +0x120 | |
| +0x188 | `std::string` | model name reported by the device | "" |
| +0x1a0 | `std::string` | MAIN (firmware) version string | "" |
| +0x1b8 | `std::string` | DSP version string | "" |
| +0x1d0.. | DSP work area (IIR tables copied from `g_psIirInitialParamTbl`, etc.) | see DSP parts | |
| +0x9c8 | `std::list<IConnectionStateObserver*>` | observers | empty |
| +0x9e0 | int | **CompEQ-switch notify mask**: number of upcoming status reports in which the hardware COMP/EQ bit is ignored | 0 |
| +0x9e4 | bool | foot-switch function already refreshed from the device in this connection | false |

The constructor also calls `MeterPool::getInstance()->initialize()` and stores `this` in a global used by the static
receive trampoline (0x10006f0b0 → `onRxData`).

`IConnectionStateObserver` vtable: slot 0 = `onConnected(const std::string& modelName, const std::string& mainVersion)`,
slot 1 = `onDisconnected(const std::string& modelName, unsigned reason)`.
`registerConnectionStateOberver(o)` (0x10006eb00): ignore null (0x80000000) / duplicates; append; then immediately call
`o->onConnected(model, mainVersion)` if state == 4, else `o->onDisconnected(model, 0)`.

### 3.2 Request API (called from other threads) [S]

| function | behaviour |
|---|---|
| `connectRequest(list<string>& names, bool force, bool wait)` 0x10006e340 | only if state == 0: log `"connect req: %d, %d"` (force, wait); under the QMutex copy `names` to +0x18, `forceSyncAll = force`, `flags |= 0x04`; `sem.release(1)`. Then, if `wait`: poll `state == 4` up to **20 × `msleep(100)`**; returns 0 when state is 4, 0x80000000 after 2 s. With `wait == false` returns 0. |
| `disconnectRequest(bool wait)` 0x10006e590 | if state ∈ {3,4}: `flags |= 0x08`, release. If `wait`: poll `state == 0` up to 20 × 100 ms (0 / 0x80000000). |
| `syncRequest()` 0x10006e800 | only if state == 4: log `"sync"`, `flags |= 0x01`, release. Otherwise silently ignored. |
| `syncAllRequest()` 0x10006e780 | unconditional: log `"sync all"`, `flags |= 0x20`, release. |
| `quitRequest()` 0x10006e890 | if thread not finished: `flags |= 0x02`, release; poll `isFinished()` up to 20 × 100 ms (0 / 0x80000000). |
| `isConnected()` | `state == 4` |
| `rxResponseIndication()` 0x10006ec30 | `flags |= 0x10`, release (same thing `onRxData` does inline). |
| `incParamUpdateCounter()` | `++paramUpdateCounter` under its mutex |
| `readAndResetParamUpdateCounter()` | returns the counter and zeroes it |
| `calculateCurrnetHash()` | `RascalParameterDB::calculateHash(this+0x125)` |
| `enableCompEqSWNotifyMask()` 0x100076740 | `this[+0x9e0] = 5` |

Flags are *level* bits: several requests of the same kind before the thread wakes collapse into one.

### 3.3 `run()` main loop (0x10006c8d0) [S]

```
idle = 0
forever:
    got = sem.tryAcquire(1, 100 ms)
    if !got and flags == 0:                       # ---- idle tick (every 100 ms) ----
        idle += 1
        if idle >= 30:                            # ---- every 3 s of continuous idleness ----
            idle = 0
            if state in (3, 4):
                if !searchDevice(connectedPortName):           # port vanished from CoreMIDI
                    disconnect(2)
                else if readAndResetParamUpdateCounter() != 0:
                    calculateHash(curHash); updateCurrnetHash(curHash)      # rewrite hash in the device
            else if state == 0:
                connect()                          # auto-(re)connect poll using the last name list
        if state == 4:
            if ++notifyLost >= 36:                 # 3.6 s without a 0x2041 meter/status report
                log "disconnect detected by notify lost"; disconnect(2)
        continue
    # ---- request processing ----
    lock; f = flags; flags = 0; unlock
    idle = 0
    if f & 0x02:  if state in (3,4): disconnect(0);  return          # quit: thread ends
    if f & 0x04:  if state == 0: connect()          else log "invalid connect request [state]";      continue
    if f & 0x08:  if state in (3,4): disconnect(1)  else log "invalid disconnect request [state]";   continue
    if f & 0x20:  if state == 3: sync(true)         else log "invalid sync request [state]" (line 0xcf); continue
    if f & 0x01:  if state == 4: sync(false)        else log "invalid sync request [state]" (line 0xda)
```
Notes
* Only one request kind is served per wake-up, in the priority order quit > connect > disconnect > sync-all > sync; the
  other bits read in the same pass are **dropped** (flags were zeroed). E.g. sync-all + sync pending together ⇒ only
  sync(true) runs (which sends everything anyway).
* `idle` is reset by every served request, so the "3 s" jobs (device re-search, hash rewrite, auto-connect) run 3 s after
  the last request activity — the hash write is thereby debounced to ≥3 s after the last parameter change.
* The auto-connect poll means that after `initialize()` the thread retries `connect()` every 3 s forever while
  disconnected (each failed attempt notifies observers with `onDisconnected(model, reason)`, see §3.5).
* Bit 0x10 ("response arrived") has no handler here; it only matters inside `waitForRecv`. A stray 0x10 wakes the loop
  and is cleared.
* The thread is started with `QThread::start(QThread::InheritPriority)` (priority value 7).

### 3.4 `searchDevice` [S]

Enumeration goes through the "wmc" WinMM-compat wrapper over CoreMIDI (`_wmc_midiOutGetNumDevs`,
`_wmc_midiOutGetDevCaps(i, &caps, 0x34)`, `_wmc_midiInGetNumDevs`, `_wmc_midiInGetDevCaps(i, &caps, 0x2c)`; the port name is
the C string at `caps+8`; how the wrapper derives that name from CoreMIDI is in `protocol-wire.md` §1.1).

`int searchDevice(int& inIndex, int& outIndex)` (0x10006ec80), used by `connect()`:
```
for name in candidateNames (list order):
    out = first output index i whose port name == name, or contains name (QString::indexOf, case-sensitive)
    if out found:
        in = first input index i whose port name == name or contains name (case-sensitive)
    if out >= 0 and in >= 0:
        inIndex = in; outIndex = out; connectedPortName(+0x30) = name; return 0
return -1
```
(An output with no matching input, or the reverse, does not count; devices whose `GetDevCaps` fails are skipped.)

`bool searchDevice(std::string name)` (0x10006d9e0), used by the 3 s presence check: same matching for the single
name; returns true iff both an output and an input match.

Candidate list (built identically in `CAGDSPCONNECTION::initialize` and `agdsp_connect`, table at 0x102cd67e0) in this
order: **"Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG06/AG03"**. The first list entry that has both ports wins,
so with several AGs attached AG01 has priority, then AG03MK2, then AG06MK2. "AG06/AG03" is the port name of the
first-generation AG06/AG03 (see §7).

### 3.5 `connect()` (0x10006cd10) [S]

Every failure path ends in the common epilogue **F(reason)**: if the comm object exists → `MIDI_DeInit()`,
`MIDI_Driver_DeInit()`, `hdlr_on_recv = null`, delete it; then **every observer gets `onDisconnected(modelName, reason)`**
(modelName is whatever is currently in +0x188; state stays 0).

| # | step | on failure |
|---|---|---|
| 1 | `searchDevice(in, out)` | not found → F(2) |
| 2 | `comm = new(nothrow) 0x20 bytes; comm->seq = 0` (other bytes uninitialised) | log "fail to create comm object." → F(2) |
| 3 | `RascalCommCtrl::hdlr_on_recv = trampoline`; `MIDI_Driver_Init(in, out, comm)` | false → handler = null, log "fail to init comm object." → F(2) |
| 4 | `MIDI_Init()`; `MIDI_SysEx_Rascal_Init()` | – |
| 5 | `getModelName(modelName)` — cmd 0x2F00 payload `10 00 00 00`; response payload (≤ 63 bytes) taken as C string; log "model name: %s" | send failure logs "Can't support this device. Application will be aborted." (nothing is aborted); any failure → F(3) |
| 6 | `getMainVersion(v)` — cmd 0x2F00 payload `11 00 00 00`; response payload must be exactly 8 bytes, used verbatim as an 8-character string → `mainVersion`; log "main version: %s" | → **F(0)** (reason 0, sic) |
| 7 | `getDSPVersion(v)` — cmd 0x2F00 payload `21 00 00 00`; response payload must be exactly 4 bytes b0..b3, formatted by the `makeVersionString` rule (§3.9) | log "fail to get DSP version." → F(4) |
| 8 | **DSP version rule**: expected = `makeVersionString({0x00,0x01,0x00,0x00})` = `"V1.00"`; plain string equality with the device's DSP version string | log "DSP version mismatch" → F(4). On match store `dspVersion`, log "DSP version : %s" |
| 9 | `stopLevelMeter()` — cmd 0x1040 payload `00`; waits for the response but ignores its content/timeout | only a *send* failure fails: log "fail to stop level meters." → F(5) |
| 10 | `getHash(devHash)` — cmd 0x2006 no payload; response payload must be 32 bytes | → F(6) |
| 11 | `calculateHash(curHash)` over the local DB (§2.3) | – |
| 12a | if `forceSyncAll` (latched by `connectRequest`): log "sync all"; `flags |= 0x20`; `sem.release()`; `forceSyncAll = false` (no hash comparison at all) | |
| 12b | else if `curHash == devHash`: `hashMatched(+0x124) = true`; log "hash match !" | |
| 12c | else: log "hash mismatch !" → **F(7)** (link is torn down again; nothing was written to the device) | |
| 13 | `startLevelMeter()` — cmd 0x1040 payload `01` (same lenient semantics as step 9) | send failure → F(8) |
| 14 | if case 12a: `++paramUpdateCounter` (forces a hash rewrite at the next 3 s idle point) | |
| 15 | `state = 3`; log "connected" | |
| 16 | if `hashMatched`: every observer gets `onConnected(modelName, mainVersion)`; `state = 4`; `footSwRefreshed(+0x9e4) = false`. Otherwise (case 12a) stay in state 3 and return; the queued sync-all request then runs `sync(true)`, which moves to state 4 and notifies (§3.7). | |

Consequences
* **Hash match** ⇒ the app assumes device == app and sends *no* parameters at connect.
* **Hash mismatch** ⇒ no automatic overwrite and no read-back (the protocol has no "read parameters" use here): the
  connect attempt fails with reason 7; the observer (DeviceManager → YQDeviceList → QML alert "Application must
  overwrite the configuration.") decides; confirming calls `YQDeviceList.requestConnection()` →
  `CAGDSPCONNECTION::agdsp_connect()` = `connectRequest(names, force = true, wait = true)` ⇒ path 12a: full sync, then hash
  rewrite 3 s later. See app-services.md for the QML side.
* Because of the 3 s auto-connect poll (§3.3), an unresolved mismatch produces `onDisconnected(model, 7)` again every
  ~3 s (each attempt redoes steps 1–12c including MIDI open/close) until the user confirms or unplugs. [S; UI dedup → app-services.md]
* Disconnect reason codes (second argument of `onDisconnected`):

| reason | origin |
|---|---|
| 0 | quit; also observer registration while not connected; also `getMainVersion` failure (sic) |
| 1 | `disconnectRequest` |
| 2 | no matching MIDI port / comm init failure at connect; port disappeared (3 s check); notify lost (3.6 s) |
| 3 | `getModelName` failed |
| 4 | DSP version unreadable or ≠ "V1.00" |
| 5 | stop-level-meter send failed |
| 6 | `getHash` failed |
| 7 | **hash mismatch** |
| 8 | start-level-meter send failed |

### 3.6 `disconnect(unsigned reason)` (0x10006d5f0) [S]

1. if comm exists: `MIDI_Driver_StopInput()`;
2. drain and destroy every queued response;
3. `hashMatched = false`; clear `modelName`, `dspVersion`, `mainVersion`, `connectedPortName`;
4. if comm exists: `MIDI_DeInit()`, `MIDI_Driver_DeInit()`, `hdlr_on_recv = null`, delete comm; `comm = null`;
5. `notifyLost = 0`; `state = 0`; `MeterPool::resetMeterData()`;
6. every observer: `onDisconnected(modelName /* now empty */, reason)`;
7. log "disconnected : %d".

No "goodbye" message is sent to the device (the level meter is not stopped). The candidate name list is kept, so the
3 s poll will try to reconnect — also after an explicit `disconnectRequest` [S]. `paramUpdateCounter` is not reset.

### 3.7 `sync(bool all)` (0x10006d870) [S]

Fixed order, all eight always called, regardless of earlier failures:

```
r1 = syncCompParams(all)      # comp ch1/ch2
r2 = syncEQParams(all)        # EQ/HPF
r3 = syncCompEQParams(all)
r4 = syncSwitchStates(all)    # cmd 0x1030: Effect1.On(76), Effect2.On(77), CompEQ.On(75), Amp.On(66) in this order
r5 = syncPanLevels(all)       # ids 2, 29, 78, 1, 79, 28, 65, 80
r6 = syncReverbParams(all)
r7 = syncAmpSimParams(all)
r8 = syncFootSWFunc(all)      # cmd 0x1050, id 81; skipped on models named "AG03"/"AG06"
if any(r1..r8): ++paramUpdateCounter
if all and state == 3:
    state = 4; log "synchronized"
    every observer: onConnected(modelName, mainVersion)
return 0
```
* `all == false` ("sync", flag 0x01): each function sends only the blocks whose parameters have dirty bits 0x1|0x8
  (foot switch: 0x8 only). `all == true` ("sync all", flag 0x20): everything is sent irrespective of dirty bits.
* Each `syncX` returns **true iff it transmitted something and every transmission was acknowledged** (verified in detail
  for `syncSwitchStates` and `syncFootSWFunc`; the others follow the same source pattern — see the DSP parts). It returns
  false when nothing was dirty or when a send/ack failed.
* The dirty bits are cleared when the values are *read* (`value(id, &v, 9)`), before transmission. A failed send
  (send error, "ack lost" after the 2 s response timeout, "invalid ack [n]") is logged and **not retried**; the parameter
  stays out of sync until it changes again or a sync-all happens. `syncSwitchStates` aborts its remaining switches after
  the first failure. No failure in `sync` causes a disconnect by itself (a dead link is detected by notify-lost / port
  search).
* `sync(true)` promotes 3 → 4 and announces the connection even if individual blocks failed.
* A `sync(true)` while already in state 4 never happens (`run` only serves flag 0x20 in state 3; in other states it logs
  "invalid sync request"). Therefore `CAGDSPCONNECTION::triggerTxAll()` is effective only between "connected" and
  "synchronized".
* Special handling in `syncSwitchStates(false)`: if CompEQ.On (75) is dirty, `compEqNotifyMask(+0x9e0) = 5` before sending.

### 3.8 Hash maintenance [S]

* `paramUpdateCounter` is incremented by: any `sync()` that transmitted something; a forced sync-all connect (step 14);
  the status handler when the device reports a changed Effect1/Effect2/CompEQ/Amp switch (§3.10).
* At each 3 s idle point in state 3/4 with the port still present: if the counter was non-zero, recompute the local hash
  and call `updateCurrnetHash(hash)` (0x10006ddb0):
  1. cmd **0x1006** with the 32 hash bytes; wait for the response; require ack byte 0
     (logs: "fail to send write hash req", "ack lost", "ack error", "ack [%d]");
  2. then cmd **0x0008** with no payload; wait; require ack 0 (same logs) [U: presumably "commit/store to flash" — name
     per protocol-wire.md];
  3. log "hash has been updated".
  Failure is only logged; the counter has already been reset, so there is no retry until the next change.
* Because ids 75–81 are outside the hashed range, toggling only those still triggers a rewrite of an identical hash.
* The stored hash therefore identifies "the last parameter set this app pushed". At the next start the app loads its
  saved current scene (id 0x10000), computes the hash and compares (step 12).

### 3.9 Version strings [S; formatting rule D via `makeVersionString`]

`makeVersionString(std::array<uchar,4>& v, std::string& out)` (0x10006fb00):
```
if v[0] != 0:  sprintf("V%X%X.%X%X", v[0], v[1], v[2], v[3])
else:          sprintf("V%X.%X%X",   v[1], v[2], v[3])
```
(each byte printed as upper-case hex without padding; `_wmc_wsprintf` is a plain `vsprintf` wrapper [U: assumed from
usage, checked dynamically through makeVersionString]). `getDSPVersion` applies the same rule inline to the 4 response
bytes. The MAIN version is not formatted at all: the 8 response bytes are the display string (shown in the UI as
`ConnectionWatcher.firmwareVersion`).

### 3.10 Unsolicited status handling relevant to the session (`onRxMeterAndStatus` 0x100075130) [S]

Runs on the MIDI receive thread for every cmd-0x2041 report (payload layout: `protocol-wire.md` §4.3). Session effects,
after the meters are stored in `MeterPool`:

```
prev = comm[4..7]; comm[4+i] = (status >> i) & 1 for the status byte at payload[0x19]
DB.lock
bit0 changed → setValue(76 Effect1.On, bit*1000, mask 4);  ++paramUpdateCounter
bit1 changed → setValue(77 Effect2.On, bit*1000, mask 4);  ++paramUpdateCounter
bit2 changed and compEqNotifyMask == 0 →
        setValue(5 Comp1.On, bit*1000, 5); setValue(11 EQ1.On, bit*1000, 5); setValue(3 HPF1.On, bit*1000, 5)
        setValue(75 CompEQ.On, bit*1000, 0); ++paramUpdateCounter
        if state == 4: log "sync"; flags |= 0x01; sem.release()        # push the three switches back as DSP blocks
bit3 changed → setValue(66 Amp.On, bit*1000, mask 4);      ++paramUpdateCounter
DB.unlock
RascalModelBridge::notifyParamChanged(...) for each changed id:
        76, 77, 5, 11, 3 with value bit*1000;  66 with the raw bit (0/1, sic)
[model-specific foot-switch part, §7]
notifyLost = 0
if compEqNotifyMask > 0: --compEqNotifyMask
```
* `compEqNotifyMask` (set to 5 by `agdsp_setParameter(75, …)` via `enableCompEqSWNotifyMask()` and by
  `syncSwitchStates`) suppresses the echo of the app's own CompEQ.On write for the next 5 status reports.
* "changed" is relative to the previous report stored in the comm object, whose bytes are uninitialised after connect —
  so the first report after connecting may or may not register as a change [S, behaviour depends on heap garbage].
* Only channel-1 switches (ids 5, 11, 3) follow the hardware COMP/EQ switch; channel 2 (32, 38, 30) is untouched here.

### 3.11 Sequence diagram

```
UI thread                 SyncThread                                   Device
   | initialize()              |                                          |
   | load scene 0x10000 → DB   |                                          |
   | start thread, 200 ms…     |                                          |
   | connectRequest(names,F,T) |                                          |
   |──flag 0x04───────────────>| searchDevice / MIDI open                 |
   | (poll state==4 ≤ 2 s)     |── 2F00 [10] model name ─────────────────>|<─ name
   |                           |── 2F00 [11] main version ───────────────>|<─ 8 chars
   |                           |── 2F00 [21] DSP version ────────────────>|<─ 4 bytes  (must give "V1.00")
   |                           |── 1040 [00] stop level meter ───────────>|<─ ack
   |                           |── 2006 get hash ────────────────────────>|<─ 32 bytes
   |                           | calculateHash(DB)                        |
   |                 ┌─ equal ─┤── 1040 [01] start meter ────────────────>|<─ ack ; 2041 reports start
   |<─onConnected────┘         | state 3→4                                |
   |                 ┌─ differ ┤ MIDI close; state 0                      |
   |<─onDisconnected(model,7)──┘   (QML alert → requestConnection())      |
   | agdsp_connect(): connectRequest(names, force=T, wait=T)              |
   |──flag 0x04───────────────>| …same handshake, no compare…             |
   |                           |── 1040 [01] ; state 3 ; flag 0x20 queued |
   |                           | sync(true): comp, EQ, compEQ, switches, pan/levels, reverb, amp, footSW ──>|<─ acks
   |<─onConnected──────────────| state 4 "synchronized"                   |
   |                           | …3 s idle…  1006 [hash32] ; 0008 ───────>|<─ acks  "hash has been updated"
   | setParameter(id,v)        |                                          |
   |──flag 0x01───────────────>| sync(false): dirty blocks only ─────────>|<─ acks
   |                           | …3 s idle…  1006 [hash32] ; 0008 ───────>|
```

---------------------------------------------------------------------------------------------------------------------

## 4. CAGDSPCONNECTION (singleton facade, 0x10004cd70..) [S]

Fields used here: +0x30 list of library observers, +0x48/+0x49/+0x4a "library modified" flags for library kinds 4, 8,
11, +0x68 `SyncThread*`. Scene/library functions (`cacheSceneDataFile`, `agdsp_loadScene`, `agdsp_saveScene`,
`agdsp_deleteScene`, `agdsp_setSecenName`, list/observer functions) are specified in presets-and-scenes.md.

`initialize()` (0x10004d120):
1. `cacheSceneDataFile()`.
2. `agdsp_loadScene(0x10000, true)` (the persisted *current scene*). OK → log "current scene has been loaded."
   Fail → log "current scene hasn't been found."; `agdsp_loadScene(0, true)` (default scene) → log "default scene has
   been loaded instead of current scene."; if that fails too → log "error: fail to initialize patameters." and the
   function will return 0x80000000 (the thread is still created).
3. If no thread yet: `new(nothrow) SyncThread(nullptr)`; `start()`; poll `isRunning()` every 200 ms; sleep another
   200 ms; build the candidate list (§3.4); `connectRequest(list, force = false, wait = true)` (blocks the caller up to
   2 s); `syncRequest()` (only effective if state 4 was reached; sends whatever the scene load left dirty — normally the
   scene load marks everything with mask 3, so this first sync transmits all blocks whose values are non-zero-changed).

`finalize()` (0x10004cf20): if thread: `quitRequest()`; poll `isFinished()` every 100 ms (unbounded); delete thread; then
free the scene cache map.

| function | behaviour |
|---|---|
| `agdsp_connect()` 0x10004df90 | no thread → −1. Build candidate list; `connectRequest(list, force = true, wait = true)`; returns 0 if state 4 within 2 s, else −1. **This is the "overwrite device" entry.** |
| `agdsp_disconnect()` 0x10004e1f0 | no thread → −1. `disconnectRequest(wait = true)`; 0 / −1. |
| `agdsp_getParameter(id, int* out)` 0x10004e220 | id > 81 → 0xFFFF8005. `valueWithLock(id, out, mask 6)`; returns 0. |
| `agdsp_setParameter(id, value, bool noSync)` 0x10004e270 | id > 81 → 0xFFFF8005. If id == 75: `thread->enableCompEqSWNotifyMask()`. `setValueWithLock(id, value, 8)` (failure → log "failt to set param [%d]", return 0). Then "library modified" tracking: with `name = g_ppszColumnNameTbl[id]` (skipped for id 81), the first of the kinds 4, 8, 11 whose flag is still clear and for which `SceneDataFactory::isValidKeyString(kind, name)` holds gets its flag set and every library observer is called with `(kind)` (vtable slot +0x28 = onLibraryStateChanged). If id == 75: `setDirty(75, 8)` (send even if unchanged). Finally, unless `noSync`: `thread->syncRequest()`. Returns 0. |
| `agdsp_setParameters(std::map<int,int>)` 0x10004e510 | DB lock; for each (id, v): id ≥ 82 → log "invalid paramterID [%d]"; else `setValue(id, v, 8)`; unlock; one `syncRequest()`. No library-modified tracking, no mask-75 handling. |
| `triggerTx()` | `thread->syncRequest()` |
| `triggerTxAll()` | `thread->syncAllRequest()` (only acted on in state 3, §3.7) |
| `agdsp_registerObserver(o)` / `agdsp_unregisterObserver(o)` | forward to the SyncThread observer list (0x80000000 if null or no thread). Registration immediately replays the current state (§3.1). |

---------------------------------------------------------------------------------------------------------------------

## 5. Timing constants (session level) [S]

| constant | value | where |
|---|---|---|
| main loop tick | 100 ms semaphore timeout | `run` |
| idle job period (port re-search, hash rewrite, auto-connect) | 30 ticks = 3 s since last request | `run` |
| notify-lost threshold | 36 ticks = 3.6 s without 0x2041 | `run` |
| response wait | 20 × 100 ms = 2 s, then "response timeout" | `waitForRecv` |
| `connectRequest/disconnectRequest/quitRequest` wait | 20 × 100 ms | callers' thread |
| thread start polling | 200 ms steps + 200 ms settle | `CAGDSPCONNECTION::initialize` |
| CompEQ notify mask | 5 status reports | `enableCompEqSWNotifyMask`, `syncSwitchStates` |
| sequence counter | 13 bit, +1 after each successful send, reset to 0 on each connect | comm object |

`waitForRecv(seq)` details relevant to ordering: it consumes semaphore tokens that belong to *requests* too (the request
flag bits stay set and are served on the next loop pass because `run` also tests `flags != 0`); if the quit bit is set
while waiting it returns an empty response immediately; responses with a different sequence number are logged
("invalid sequnce numer of response [%d:%d] !") and discarded.

---------------------------------------------------------------------------------------------------------------------

## 6. State machine summary

| state | event | action | next |
|---|---|---|---|
| 0 | connect request / 3 s idle poll | `connect()` | 0 (fail → onDisconnected(reason)), 3 (forced), 4 (hash match → onConnected) |
| 0 | disconnect / sync / sync-all request | log "invalid … request" (syncRequest is dropped at the caller) | 0 |
| 3 | sync-all request | `sync(true)` → onConnected | 4 |
| 3 | sync request | log "invalid sync request" | 3 |
| 3, 4 | disconnect request | `disconnect(1)` | 0 |
| 3, 4 | 3 s idle: port missing | `disconnect(2)` | 0 |
| 3, 4 | 3 s idle: port present, counter ≠ 0 | write hash (0x1006 + 0x0008) | same |
| 4 | sync request | `sync(false)` | 4 |
| 4 | 36 ticks without status report | `disconnect(2)` | 0 |
| 4 | connect request | log "invalid connect request" (and `connectRequest` itself ignores it when state ≠ 0) | 4 |
| any | quit request | `disconnect(0)` if 3/4; thread exits | – |

State 3 has no notify-lost supervision; if the queued sync-all were lost the session would stay in 3 (port re-search
still applies).

---------------------------------------------------------------------------------------------------------------------

## 7. Model differences inside the session layer [S]

The session code branches on the **model name string reported by the device** (cmd 0x2F00/0x10), and only in two places,
both testing for exactly `"AG03"` or `"AG06"`:

| place | name == "AG03" or "AG06" | any other name (AG01, AG03MK2, AG06MK2 …) |
|---|---|---|
| `syncFootSWFunc` (0x1000747a0) | returns false immediately: foot-switch function (id 81, cmd 0x1050 payload `10 nn`) is never sent | sent when dirty (mask 8) or on sync-all; value = DB value / 1000 |
| `onRxMeterAndStatus` (0x100075130) | second code variant: different meter layout (see wire part); status bits 0..4 only; **no** foot-switch byte is read; `setValue(81, comm[11]*1000, 4)` is executed on every report with the never-written (uninitialised) comm byte and without notification | first variant: status bits 0..6 latched, `comm[11] = payload[0x1b]`; once per connection (`footSwRefreshed == false`): log "refresh FootSWFunc = %d", `setValueWithLock(81, comm[11]*1000, 4)`, `notifyParamChanged(81, …)`, `footSwRefreshed = true` |

Everything else in `SyncThread` is model-independent: all eight sync blocks, all four switches (Effect1, Effect2, CompEQ,
Amp) and both channels' parameters are transmitted to every model; which of them a given model actually implements is
decided by the device firmware and by the UI (which controls exist per model — see the UI parts and
`AGProductInfo` in app-services.md). [U: the literal names "AG03"/"AG06" look like the first-generation AG03/AG06
(MIDI port "AG06/AG03", `ConnectionWatcher.connectedAG1st`); what name strings real AG01/AG03MK2/AG06MK2 units return
could not be checked without hardware — see §10.]

Port-name candidates and their priority: §3.4. Model capability flags exposed to QML: app-services.md.

---------------------------------------------------------------------------------------------------------------------

## 8. Rebuild guidance (behaviour that must be kept vs. incidental)

Keep: handshake order and the "V1.00" DSP-version gate; hash definition (bit-exact, or the device will always be
"mismatched" against configurations written by the original app — harmless but triggers the overwrite prompt); never
pushing parameters without either a hash match or user confirmation; sync block order; stop-meter before / start-meter
after the handshake; hash write (0x1006 then 0x0008) debounced ~3 s after changes; 2 s response timeout; link
supervision by status reports (3.6 s) and port presence (3 s).

Incidental / may be improved: dropped coincident request flags; no retry of failed blocks; reason 0 for main-version
failure; uninitialised comm bytes; raw 0/1 notification value for Amp.On; perpetual 3 s reconnect attempts with
repeated mismatch notifications.

---------------------------------------------------------------------------------------------------------------------

## 9. Verification status

**Dynamically verified against the original binary** (pure functions called through the Rosetta harness
`harness/session/gen.cpp`; no Qt application, MIDI, audio or threads; results stored in
`reference/vectors/session.json`, reproduced by `reference/session.py`; `python3 -I reference/test_session.py`
→ "OK: 564 vectors"):

| what | original function | vectors |
|---|---|---|
| hash primitive | `calculateMD3` 0x10004fa00 (incl. check that exactly 32 output bytes are written) | 64 (lengths 0…>300, random data) |
| DB hash = MD3 over `value[0..74]` as int32 LE; ids 75–81 and dirty bits do not influence it; id 0 / id ≥ 82 rejected with 0x80000000 | `RascalParameterDB::calculateHash`, `setValue` | 60 |
| DB value/dirty semantics (set only on change, read clears mask, setDirty, isDirty, isDirty range) | `setValue`, `value`, `setValueWithLock`, `valueWithLock`, `setDirty`, `isDirty` ×2 | 400 operations, state carried across them |
| DSP version formatting (`V%X.%X%X` / `V%X%X.%X%X`) | `SyncThread::makeVersionString` | 40 |

All lines tagged [D] in §2 are covered by these vectors.

**Static only** (read from disassembly, cross-checked between caller and callee, never executed): everything about
`SyncThread` (constructor, `run()`, request flags, `searchDevice`, `connect()`, `disconnect()`, `sync()`, the eight
`sync*` blocks, status/meter handling, hash rewrite timing), `CAGDSPCONNECTION`, `CGRascalApp`, the port-name matching
rule, and the model-name comparisons. No real device and no MIDI port was opened, so **no part of the handshake has
been observed on the wire**; byte formats are the wire part's responsibility (`protocol-wire.md`).

## 10. Open questions / unverified

1. **Model-name strings reported by real hardware** (command "get model name"). The app compares the reported string
   with "AG03"/"AG06" (legacy branch) in `SyncThread` and with "Yamaha AG01"/"Yamaha AG03MK2"/"Yamaha AG06MK2"/"AG03"/
   "AG06" in `ConnectionWatcher`. That MK2/AG01 devices answer with the "Yamaha …" form is inferred from those
   comparisons, not observed.
2. Whether first-generation AG03/AG06 (MIDI port "AG06/AG03") really complete this handshake (DSP version "V1.00",
   hash read) is unknown; the code path exists, the UI has `connectedAG1st` restrictions, but nothing was tested.
3. The purpose of the command sent right after the hash write (0x0008, see wire part) is unknown ("commit/store" is a
   guess).
4. `CGRascalApp` byte 0 ("no sync" flag checked before `syncRequest`) — no writer found; treated as always 0.
5. Some comm/response buffers are used without full initialisation in the original (noted in §3); a rebuild should
   zero them. Behavioural impact on real devices unknown.
6. Return-value handling of the individual `sync*` blocks was read in detail only for `syncSwitchStates` and
   `syncFootSWFunc`; the others are assumed to follow the same pattern (send; on send failure abort the pass).
7. Race behaviour (GUI thread writing the DB while the thread syncs; coincident request flags being dropped) is
   described from the code, not reproduced.
8. `ylib_MD5*` exist in the binary but have **no callers in the session layer** (only `MD5Final → MD5Update`
   internally); they are not needed for a rebuild.

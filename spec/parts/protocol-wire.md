# Rascal wire protocol (AG Controller 1.0.2 ⇄ Yamaha AG01 / AG03MK2 / AG06MK2)

Status legend: **[S]** read from disassembly (static), **[D]** additionally confirmed by calling the original
code in the harness, **[U]** unverified / inferred. Addresses are original-image VM addresses.
No real device was available: everything about what the *device* sends is known only from what the app's
parser accepts.

## 1. Transport

### 1.1 CoreMIDI usage (wmc = "Windows multimedia compat" wrapper) [S]

| Step | Original code | CoreMIDI call |
|---|---|---|
| client | static init `0x100082bc0` (CMIDIWORK @0x102cf6690) | `MIDIClientCreate("AG_DSP_CONTROLLER", static_midiNotifyProc, …)` |
| enumerate | `wmc_midiOutGetNumDevs/GetDevCaps`, `wmc_midiInGetNumDevs/GetDevCaps` | `MIDIGetNumberOfDestinations/MIDIGetDestination(i)`, `MIDIGetNumberOfSources/MIDIGetSource(i)`, name = `kMIDIPropertyName` of the **endpoint** (UTF-8, truncated to 31 chars; `"**ERROR**"` if unreadable) |
| open in | `CHMIDIIN::open` 0x100081ac0 | `MIDIInputPortCreate(client,"Input",ReadProc)`, `MIDIPortConnectSource(port, MIDIGetSource(idx))` |
| open out | `wmc_midiOutOpen` 0x100081f10 | `MIDIOutputPortCreate(client,"Output")`, `MIDIGetDestination(idx)` |
| send | `wmc_midiOutLongMsg` 0x1000825f0 | one `MIDIPacketList` with ONE packet, timestamp 0, whole SysEx; `MIDISend` |
| close | `wmc_midiInClose/OutClose` | `MIDIPortDisconnectSource`, `MIDIFlushOutput`, `MIDIPortDispose` |

* **Hot-plug**: `CMIDIWORK::static_midiNotifyProc` only does `NSLog("MIDI notify: %d", messageID)`. Device
  arrival/removal is detected by **polling** in `SyncThread::run` (§5): every 3 s `searchDevice` re-enumerates endpoints.
* **Endpoint selection** (`SyncThread::searchDevice(int&,int&)` 0x10006ec80): for each candidate name in the
  connect-request list (the app passes "Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2"; order: see session doc),
  scan destinations 0..n-1 and take the **first** whose endpoint name equals the candidate or *contains* it
  (case-sensitive substring, `QString::indexOf`); then the same over sources. Both must be found. The indices found are
  passed to `MIDI_Driver_Init(inIdx, outIdx, user)`. No entity/device/unique-ID properties are consulted; no port-number logic
  beyond "first match".
* Device number nibble: byte at 0x102cf2434; the only two references in the binary read it (BSS, never written) ⇒ **0**. Outgoing byte 3 is
  `type<<4 | 0`. On receive the nibble is ignored (wildcard).

### 1.2 Send path and pacing [S]

`MIDI_Send_Rascal_SysEx_Msg_Sync_s` → `MIDI_Send_SysEx_Msg_XG_s` (0x10005ba30) → `MIDI_Driver_Send_Msg` (0x10005b2b0).

* Guard: fails (returns -1, log "送信中/未接続…") if `sending` flag (0x102cf23cc) is set or `connected` flag (0x102cf23cd) is clear.
  `MIDI_Init` sets sending=0, connected=1; `MIDI_DeInit` sets sending=1, connected=0.
* Total frame length must be ≤ 0x200 (512) bytes, else -1 ("はみ出す").
* `MIDI_Driver_Send_Msg`: second guard flag (0x102cf21a0); sends, then waits for the completion event up to **1000 ms**
  total. On completion both flags are cleared (`MIDI_Finish_Send`) and 1 is returned; on timeout 0 is returned and the driver flag
  stays set (no further sends until re-init). With CoreMIDI the event is signalled right after `MIDISend` returns, so sends are
  effectively synchronous with no inter-message delay. Return of `_XG_s`: 0 ok, -1 guard/size, -2 driver failure.
* There is **no retry** of a send anywhere.

### 1.3 Receive path [S]

`CHMIDIIN` ReadProc (0x100082770) reassembles SysEx from MIDIPackets into a 0x400 buffer:
* packet starting with F0: copy data bytes until a byte ≥0x80; that byte (whatever it is) is replaced by F7 and the
  message delivered; remaining bytes of the packet are discarded. No terminator in packet ⇒ continue with next packet(s).
* packet starting with a data byte while in SysEx: appended (dropped if it would exceed 0x400); a status byte terminates as above.
* packet starting with another status byte: a pending SysEx is closed with F7 and delivered; the short message is passed as
  MIM_DATA, which `MIDI_DRV_WORK::_midiInProc` **ignores** (only MIM_LONGDATA 0x3C4 is handled). So all channel/realtime
  MIDI is ignored.
* Delivery copies into one of 64 queued 0x200-byte buffers; a message longer than 0x200 is truncated and flagged
  MIM_LONGERROR, which is ignored (⇒ **max received frame 512 bytes**).
* `_midiInProc` (0x10005aeb0) feeds every byte to `MIDI_Parse_Recv_Byte`.

Parser (`MIDI_Parse_Recv_Byte` 0x10005be30 → XG layer 0x10005b5e0 → Rascal layer 0x10005c0e0) [D for type 1–3 frames; bulk path S]:

```
F0 43 tn 3E 1C 78 00  <seqLo seqHi cmdLo cmdHi>  <7-bit packed payload…>  F7
```
1. `F0` starts; next byte must be `43` (Yamaha) else message ignored.
2. third byte `tn`: n ignored; t = high nibble: 1,2,3 = plain message; 0 = bulk (two length bytes `hi lo` follow the first
   ID byte, 7 bits each, and a checksum byte precedes F7: sum of ID bytes 2..4 + data + checksum ≡ 0 mod 128); t ≥ 4 ignored.
3. four ID bytes must equal `3E 1C 78 00` (registered by `MIDI_SysEx_Rascal_Init`), else ignored.
4. first 4 data bytes are stored raw: seq = b0 | b1<<8, cmd = b2 | b3<<8. The rest is unpacked 7→8 (§2.2).
5. at F7 (or a new F0): `cmd & 0xBFFF` is looked up in the receive table (§4.1); the message is dropped unless the
   type nibble equals the table's type and `4 + payloadLen ≥ minLen + 2`. Accepted messages become a `RascalRecvData`
   and go to `RascalCommCtrl::hdlr_on_recv` → `SyncThread::onRxData`.

**Checksum**: none in type 1/3 messages. The bulk form (type 0) with checksum exists in the generic XG layer for both
directions, but the Rascal layer only ever sends type 1 or 3, and every receive-table entry requires type 1 or 3 ⇒
bulk/checksum is **unused**.

## 2. Framing

### 2.1 Outgoing frame [D]

`MIDI_Make_Rascal_SysEx_Msg(cmd, seq14, data, len, out)` (0x10005c520):

| offset | bytes | meaning |
|---|---|---|
| 0 | F0 43 | SysEx, Yamaha |
| 2 | `1n` if `cmd & 0x1000` else `3n` | XG type nibble (1 = parameter change / write, 3 = request), n = device number = 0 |
| 3 | 3E 1C 78 00 | Rascal model ID |
| 7 | seqLo seqHi | `seq14 & 0xFF`, `seq14 >> 8` (raw little-endian 16-bit; caller keeps both < 0x80) |
| 9 | cmdLo cmdHi | command code, raw little-endian (both bytes < 0x80 for all codes used) |
| 11 | packed payload | ceil(8·len/7) bytes |
| last | F7 | |

Frame length = 12 + ceil(8·len/7). Limit 512 ⇒ **max payload 437 bytes** (len ≥ 438 returns 0 / -1).
Sequence: 13-bit counter n in the comm object; `seq14 = (n & 0x7F) | ((n & 0x1F80) << 1)` i.e. seqLo = n & 0x7F,
seqHi = (n >> 7) & 0x3F; n = (n+1) & 0x1FFF after each successful send.

### 2.2 7/8-bit packing [D both directions]

Bit stream, LSB first. Encode: `acc |= byte << nbits; nbits += 8; while nbits >= 7: emit acc & 0x7F; acc >>= 7; nbits -= 7`;
at the end, if nbits > 0 emit the remaining bits (high bits zero). Decode: `acc |= (b & 0x7F) << nbits; nbits += 7;
if nbits(before add) > 0: emit acc & 0xFF; acc >>= 8; nbits -= 8` ⇒ N packed bytes give floor(7N/8) bytes
(always exactly the original length). Decoded payload buffer is 508 bytes.

## 3. Commands sent by the app

All sends are inlined copies of `SyncThread::SendBytesAsync` followed by `waitForRecv(seq14)` (§5).
"ack" = response of the same code carrying one byte; 0 = OK, anything else is an error ("ack [%d]" / "invalid ack [%d]");
missing response = "ack lost".

| Cmd | Type | Used by | Request payload | Response |
|---|---|---|---|---|
| 0x2F00 | 3 | getModelName / getMainVersion / getDSPVersion | u32 LE sub-code: 0x10 / 0x11 / 0x21 | type 1, 0x2F00: u16 LE sub-code, then data: 0x10 → 16 bytes model name (NUL-padded ASCII); 0x11 → 8 bytes ASCII main version; 0x21 → 4 bytes b0..b3, shown as "V%X%X.%X%X" (b0≠0) or "V%X.%X%X" (b1,b2,b3) |
| 0x2006 | 3 | getHash | none | type 1, 0x2006: 32 bytes hash |
| 0x1006 | 1 | updateCurrnetHash step 1 | 32 bytes hash | type 3 ack |
| 0x0008 | 3 | updateCurrnetHash step 2 (only if step-1 ack == 0) | none | type 3 ack; meaning "commit/store" is [U] |
| 0x1040 | 1 | startLevelMeter / stopLevelMeter | 1 byte: 01 start, 00 stop | type 3 ack (content not checked, timeout ignored) |
| 0x1000 | 1 | syncCompParams, syncEQParams, syncCompEQParams, syncPanLevels, syncReverbParams, syncAmpSimParams | one or more records `u16 addr, u16 (n-1), n × u16 value` (all LE, n ≤ 10 per record) | type 3 ack |
| 0x1030 | 1 | syncSwitchStates | 2 bytes: switch index 0..3, state 0/1 | type 3 ack |
| 0x1050 | 1 | syncFootSWFunc | 2 bytes: 0x10, value (= param 0x51 / 1000) | type 3 ack |

Notes
* 0x1000 records: comp and EQ send one record per message; reverb (and, by identical code shape, amp-sim / pan-levels)
  concatenate several records into one message. A helper that would exceed 10 values yields an empty payload [S].
  Address bases seen: comp ch·15+0x2D+offset, reverb 0x210+offset (contents: see DSP parts).
* 0x1030 index → RascalParameterDB id: 0→0x4C, 1→0x4D, 2→0x4B, 3→0x42. Writing index 2 from the UI arms the
  "notify mask" (5 status reports are ignored for that bit, `enableCompEqSWNotifyMask` does the same; it is not a wire command).
* 0x1050 is skipped when the stored model string is exactly "AG03" or "AG06".
* `SendBytesAsync` itself has no callers. No other command code is sent anywhere in the binary.

## 4. Incoming messages

### 4.1 Receive table (0x102b76080) and RascalRecvData variants [D, except 0x2F7F, BootVer, EEPROM, ModEEPROM: S]

`RascalRecvData { int cmd = rawCmd & 0x3FFF; u16 seq (raw); i64 len = 4+payloadLen; CmdVal* val }`. D[i] = decoded payload byte i.

| cmd | type | minLen | variant | layout |
|---|---|---|---|---|
| 0x1000, 0x1006, 0x0008, 0x1030, 0x1040, 0x1050 | 3 | 1 | CmdValAck | ack = D[0] |
| 0x2000 | 1 | 4 | CmdValRuntimeR | u16 addr = D[0..1], u16 n1 = D[2..3], (n1+1) × u16 from D[4..] (never requested by the app) |
| 0x2006 | 1 | 32 | CmdValHashR | 32 bytes D[0..31] |
| 0x2030 | 1 | 3 | CmdValGetSw | 3 bytes D[0..2] (never requested) |
| 0x3010 | 1 | 3 | CmdValCodecCtrl | 3 bytes D[0..2] (never requested) |
| 0x300F | 1 | 4 | CmdValDspCmd | D[0], D[1], u16 n = D[2..3], n bytes from D[4..] (never requested) |
| 0x2041 | 1 | 25 | CmdValStReport | see 4.3 |
| 0x2050 | 1 | 2 | CmdValGetFootSw | D[0], D[2] (never requested) |
| 0x2F00 | 1 | 2 | CmdValSysInfo | u16 sub = D[0..1]; sub 0x00 Sense: D[2]; 0x10 Model: D[2..17]; 0x11 AppVer: D[2..9]; 0x12 BootVer: D[2..9]; 0x21 DspVer: D[2..5]; 0x80 EEPROM: D[2]; 0x81 RunningSt: u16 D[2..3], u32 D[4..7]; 0xFF80 ModEEPROM: D[2]; other: raw bytes |
| 0x2F7F | 1 | 0 | CmdValByte | raw bytes |

Bits 14/15 of the raw command are masked off; their meaning (e.g. error flag) is [U].

### 4.2 Solicited vs unsolicited (`SyncThread::onRxData` 0x100075000) [S]

* cmd == 0x2041 → `onRxMeterAndStatus` (unsolicited, any seq).
* else if raw seq ≤ 0x3FFF → queued as a response and the waiter is woken (`rxResponseIndication`: flag 0x10 + semaphore).
* else (seq bit 14 set) → dropped.
`waitForRecv` pops queued responses and returns the first whose raw seq equals the seq14 sent; others are logged
"invalid sequnce numer of response [expected:got]" and discarded.

### 4.3 Meter/status report 0x2041 (`onRxMeterAndStatus` 0x100075130) [S]

Payload: D[0] = n (number of meters, 10 or 11), D[1] unused, D[2..2+2n) = n × u16 LE meter values, then status bytes:
n ≠ 11: sw = D[23], D[24] unused, fsw = D[25]; n = 11: sw = D[25], D[26] unused, fsw = D[27]. (D[22] is also stored, unused.)

Meter value → 0..126: 0 if raw = 0; 126 if raw ≥ 0x8000; else dB = 20·log10(raw/32767); 0 if dB ≤ −126;
else 126 − trunc(−0.5 − dB), clamped to 126.

| meter | MeterPool (group,index) |
|---|---|
| m0, m1 | (0,0), (0,1) |
| m2 | (1,0) after gain-reduction rule with DB ids 0x4B, 0x05 (enable), 0x08 (subtracted, /1000 rounded), 0x07 (==1100 ⇒ 0) |
| m3 | (1,1) same rule with ids 0x20 (enable), 0x23, 0x22 |
| m4..m9 | (2,0),(2,1),(3,0),(3,1),(4,0),(4,1) |
| m10 (only if n = 11 and model is not "AG03"/"AG06") | (5,0) |

Gain-reduction rule: enable ≤ 0 ⇒ 126; third id == 1100 ⇒ 0; else max(0, conv(m) − trunc(p/1000 + 0.5)).

Switch byte `sw` (bit → DB id, value = bit×1000, written only when the bit changed):
bit0 → 0x4C, bit1 → 0x4D, bit2 → 0x05, 0x0B, 0x03 and 0x4B (skipped while notify mask > 0; when applied in state 4 it
also raises a sync request), bit3 → 0x42. Bits 4 (and 5, 6 on non-AG03/AG06) are stored but unused.
`fsw`: models other than "AG03"/"AG06": on the first report after connect → DB id 0x51 = fsw×1000 ("refresh FootSWFunc = %d").
For "AG03"/"AG06" the code writes id 0x51 from a field that is never filled on that path (always 0) [S].
Every report resets the notify-lost counter and decrements the notify mask.

## 5. Timing [S]

| Item | Value |
|---|---|
| response wait | 20 × 100 ms = 2 s (`waitForRecv`), then "response timeout"; no retry |
| send completion wait | 1000 ms |
| receive-buffer wait in driver callback | up to 5000 ms |
| run-loop tick | 100 ms semaphore wait |
| notify lost | in connected state (4) each idle tick increments a counter; a 0x2041 report clears it; at 36 (≈3.6 s) → "disconnect detected by notify lost" |
| periodic check | every 30 idle ticks (≈3 s): state 3/4 → re-search endpoint (gone ⇒ disconnect); if parameters changed → recompute hash and send 0x1006 + 0x0008; state 0 → try connect |
| meter period | set by the device; not in the app [U] |

## 6. Byte-exact examples

Host → device, produced by the original `MIDI_Make_Rascal_SysEx_Msg` [D]:

| What | cmd / seq14 / payload | Frame |
|---|---|---|
| getModelName | 0x2F00 / 0 / 10 00 00 00 | `F0 43 30 3E 1C 78 00 00 00 00 2F 10 00 00 00 00 F7` |
| getMainVersion | 0x2F00 / 1 / 11 00 00 00 | `F0 43 30 3E 1C 78 00 01 00 00 2F 11 00 00 00 00 F7` |
| getDSPVersion | 0x2F00 / 2 / 21 00 00 00 | `F0 43 30 3E 1C 78 00 02 00 00 2F 21 00 00 00 00 F7` |
| getHash | 0x2006 / 3 / – | `F0 43 30 3E 1C 78 00 03 00 06 20 F7` |
| writeHash | 0x1006 / 4 / 01 09 11 … F9 (32 bytes) | `F0 43 10 3E 1C 78 00 04 00 06 10 01 12 44 48 11 24 4A 18 39 02 25 0A 15 2B 58 34 71 72 05 4C 18 32 66 50 29 63 66 0D 1C 39 74 6C 61 53 47 4F 0F F7` |
| commitHash | 0x0008 / 5 / – | `F0 43 30 3E 1C 78 00 05 00 08 00 F7` |
| startLevelMeter | 0x1040 / 6 / 01 | `F0 43 10 3E 1C 78 00 06 00 40 10 01 00 F7` |
| stopLevelMeter | 0x1040 / 7 / 00 | `F0 43 10 3E 1C 78 00 07 00 40 10 00 00 F7` |
| switch_idx2_on | 0x1030 / 8 / 02 01 | `F0 43 10 3E 1C 78 00 08 00 30 10 02 02 00 F7` |
| footsw_func3 | 0x1050 / 9 / 10 03 | `F0 43 10 3E 1C 78 00 09 00 50 10 10 06 00 F7` |
| runtime_write_addr2d_n3 | 0x1000 / 0x0100 (n=128) / addr 0x002D, n-1=2, values 1234 FFFF 8000 | `F0 43 10 3E 1C 78 00 00 01 00 10 2D 00 08 00 40 46 44 7F 7F 01 00 04 F7` |
| coordinator_example | 0x1234 / 0x56 / 01 80 FF 10 7F | `F0 43 10 3E 1C 78 00 56 00 34 12 01 00 7E 07 71 0F F7` |

Device → host, synthetic frames fed to the original `MIDI_Parse_Recv_Byte` with a hook on `hdlr_on_recv` [D]
(these show what the app *accepts*; they are not captures from a device):

| What | Frame | Parsed by original |
|---|---|---|
| ack_1000_ok | `F0 43 30 3E 1C 78 00 00 01 00 10 00 00 F7` | CmdValAck ack=0, seq 0x0100 |
| ack_1030_err5 | `F0 43 30 3E 1C 78 00 08 00 30 10 05 00 F7` | CmdValAck ack=5 |
| ack_flag4000 | `F0 43 30 3E 1C 78 00 01 00 00 50 05 00 F7` | raw cmd 0x5000 accepted as 0x1000, ack=5 |
| ack_wrong_type1 | `F0 43 10 3E 1C 78 00 01 00 00 10 00 00 F7` | dropped (ack must be type 3) |
| sysinfo_model | `F0 43 10 3E 1C 78 00 00 00 00 2F 10 00 04 3A 04 66 4C 26 4B 64 00 00 00 00 00 00 00 00 00 00 00 F7` | Model "AG03MK2" (16 bytes) |
| sysinfo_mainver | `F0 43 10 3E 1C 78 00 01 00 00 2F 11 00 58 0A 63 45 4C 19 20 40 00 01 F7` | AppVer "V1.23   " |
| sysinfo_dspver | `F0 43 10 3E 1C 78 00 02 00 00 2F 21 00 00 08 20 60 00 F7` | DspVer 00 01 02 03 → "V1.23" |
| hash | `F0 43 10 3E 1C 78 00 03 00 06 20 20 43 0A 1D 4A 34 29 53 27 51 26 55 3A 15 6B 56 2E 5F 42 0D 2B 76 2C 5A 35 6D 5E 45 1B 57 6E 5D 3C 7B 7A 7D 0B F7` | 32 hash bytes A0..BF |
| hash_short29 | `F0 43 10 3E 1C 78 00 03 00 06 20 20 43 0A 1D 4A 34 29 53 27 51 26 55 3A 15 6B 56 2E 5F 42 0D 2B 76 2C 5A 35 6D 5E 45 1B 57 6E 5D 3C 01 F7` | dropped (payload < 30) |
| streport_n10 | `F0 43 10 3E 1C 78 00 7F 7F 41 20 0A 2A 05 00 21 20 44 01 12 08 4C 28 40 42 41 0A 07 2C 20 38 11 01 06 05 19 02 37 18 2C 00 F7` | n=10, meters 0x1001…0x190A, sw=0x0D, fsw=0x02 |
| streport_n11 | `F0 43 10 3E 1C 78 00 00 00 41 20 0B 2A 05 00 22 20 48 01 22 08 0C 29 40 44 41 12 07 4C 20 38 12 01 0A 05 29 16 28 01 2D 49 74 02 F7` | n=11, meters 0x2001…0x2A0B, sw=0x4A, fsw=0x05 |
| unknown_cmd | `F0 43 10 3E 1C 78 00 02 00 22 22 01 04 0C 00 F7` | dropped |
| wrong_model_id | `F0 43 30 3E 1C 78 01 01 00 00 10 00 00 F7` | dropped |
| terminated_by_F0 | `F0 43 30 3E 1C 78 00 01 00 00 10 00 00 F0` | accepted (a new F0 ends the previous message) |

Other parser facts confirmed the same way: device-number nibble ignored; type 2 dropped; leading channel/realtime bytes before F0
ignored; a 0-byte ack payload is still accepted (ack byte then comes from the previous message's buffer); 0x2006 is accepted from
30 payload bytes and 0x2041 from 23, the missing bytes being stale buffer content — a re-implementation should require the full
32 / 26 / 28 bytes instead.

### Verification summary

* `reference/vectors/wire.json`: 158 frames built by the original encoder (payload lengths 0–64 random and all-FF, 60 random
  length/command/sequence cases, the 430–440 size limit, every real command) and 34 receive-parser cases.
* `python3 -I reference/test_wire.py`: 834 checks, 0 failures (158/158 frames byte-identical; all 34 parser cases agree on
  accept/drop, cmd, seq, length and variant fields).
* Not executed, read from disassembly only: CoreMIDI wrapper, endpoint search, send pacing, `waitForRecv`, `onRxData`,
  `onRxMeterAndStatus`, run-loop timing, every sync* envelope.

## 7. Open questions / unverified

* Everything device-side: actual endpoint names, meter period, meaning of ack codes ≠ 0, command 0x0008, raw-cmd bits 14/15,
  D[1] and the unused status bytes of 0x2041.
* Which model strings the device returns for sub 0x10 (the code compares against "AG03"/"AG06").
* Whether amp-sim and pan-level messages really concatenate records like reverb does: same code shape seen, loop not traced line by line.
* The gain-reduction meter rule and switch-bit → parameter-id mapping are read from one pass over a 5.6 KB function; ids are
  RascalParameterDB numbers (names: see the parameter part). The third argument of `setValue` (4, 5 or 0) was not interpreted.
* For the session doc: state value 4 at SyncThread+0x10 is the state in which notify-lost counting and switch-triggered sync happen;
  flag bits at +0x108: 0x01 sync, 0x02 quit, 0x04 connect, 0x08 disconnect, 0x20 sync-all, 0x10 response arrived.

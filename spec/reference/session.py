"""Reference implementation of the pure parts of the AG Controller session logic.

Re-implementation from the disassembly of AGController 1.0.2 (see spec/parts/session-and-sync.md).
Python 3, standard library only.

Verified bit-exactly against the original binary (through the Rosetta harness, vectors in vectors/session.json):
  * calculate_md3                       <- calculateMD3(void const*, unsigned long, unsigned char*)   0x10004fa00
  * ParameterDB (set/value/dirty/hash)  <- RASCAL::RascalParameterDB::*                                0x100066940..
  * make_version_string                 <- RASCAL::SyncThread::makeVersionString                       0x10006fb00
Read statically only (not executed in the original): search_device, convert_to_short_model_name,
connection-flag derivation, constants.
"""
import struct

# ---- constants (static reading) -------------------------------------------------------------------------------
PARAM_COUNT = 82              # ids 0..81; valid for the DB: 1..81
HASHED_BYTES = 300            # value[0..74] as int32 LE
ERR = -0x80000000             # 0x80000000 as signed int
EXPECTED_DSP_VERSION = "V1.00"            # makeVersionString({0,1,0,0})
MIDI_PORT_CANDIDATES = ["Yamaha AG01", "Yamaha AG03MK2", "Yamaha AG06MK2", "AG06/AG03"]   # search priority order
FIRST_GEN_MODEL_NAMES = ("AG03", "AG06")  # model names that switch SyncThread to the legacy branches

DIRTY_SCENE_TX = 0x1          # set by scene load / hardware COMP-EQ switch; consumed by sync*
DIRTY_SCENE_UI = 0x2          # set by scene load; consumed by agdsp_getParameter
DIRTY_DEVICE_UI = 0x4         # set by status reports; consumed by agdsp_getParameter
DIRTY_UI_TX = 0x8             # set by UI writes; consumed by sync*
MASK_SYNC = DIRTY_SCENE_TX | DIRTY_UI_TX      # 9

TICK_MS = 100
IDLE_TICKS = 30               # 3 s: port re-search / hash rewrite / auto-connect
NOTIFY_LOST_TICKS = 36        # 3.6 s without 0x2041 report
RESPONSE_WAIT_TICKS = 20      # 2 s
COMPEQ_NOTIFY_MASK = 5        # status reports ignored after writing CompEQ.On

DISCONNECT_REASON = {
    0: "quit / observer registered while offline / main-version read failed",
    1: "disconnect requested",
    2: "MIDI port not found, comm init failed, port vanished or status notifications lost",
    3: "model-name read failed",
    4: "DSP version unreadable or != V1.00",
    5: "stop-level-meter send failed",
    6: "hash read failed",
    7: "hash mismatch (device configuration differs from the app's)",
    8: "start-level-meter send failed",
}

SYNC_ORDER = ["syncCompParams", "syncEQParams", "syncCompEQParams", "syncSwitchStates",
              "syncPanLevels", "syncReverbParams", "syncAmpSimParams", "syncFootSWFunc"]


# ---- hash ---------------------------------------------------------------------------------------------------------
def calculate_md3(data: bytes) -> bytes:
    """32-byte rotating byte-sum ("calculateMD3"; it is not MD5)."""
    out = bytearray(32)
    k = 0
    for b in data:
        r = k & 7
        x = b ^ 0xA5
        x = ((x << r) | (x >> (8 - r))) & 0xFF
        j = (k >> 3) & 0x1F
        out[j] = (out[j] + x) & 0xFF
        k = (k + 13) & 0xFFFFFFFF
    return bytes(out)


def hash_of_values(values) -> bytes:
    """values: sequence indexed by parameter id (index 0 unused, must be 0); ids >= 75 are ignored."""
    v = list(values) + [0] * 75
    return calculate_md3(struct.pack("<75i", *v[:75]))


class ParameterDB:
    """RASCAL::RascalParameterDB semantics (locking omitted)."""

    def __init__(self):
        self.value = [0] * PARAM_COUNT
        self.dirty = [0] * PARAM_COUNT

    @staticmethod
    def _valid(pid):
        return 1 <= pid <= 81

    def set_value(self, pid, v, mask):
        if not self._valid(pid):
            return ERR
        if self.value[pid] != v:
            self.value[pid] = v
            self.dirty[pid] |= mask
        return 0

    def get_value(self, pid, mask):
        """returns (ret, value or None); clears `mask` in the dirty word."""
        if not self._valid(pid):
            return ERR, None
        self.dirty[pid] &= ~mask & 0xFFFFFFFF
        return 0, self.value[pid]

    def set_dirty(self, pid, mask):
        if not self._valid(pid):
            return ERR
        self.dirty[pid] |= mask
        return 0

    def is_dirty(self, pid, mask):
        return (self.dirty[pid] & mask) != 0

    def is_dirty_range(self, first, last, mask):
        if first > last:
            return False
        return any(self.dirty[i] & mask for i in range(first, last + 1))

    def calculate_hash(self) -> bytes:
        return hash_of_values(self.value)


# ---- version strings ------------------------------------------------------------------------------------------
def make_version_string(v) -> str:
    """4 raw bytes -> display string (DSP version)."""
    v0, v1, v2, v3 = v
    if v0 != 0:
        return "V%X%X.%X%X" % (v0, v1, v2, v3)
    return "V%X.%X%X" % (v1, v2, v3)


def main_version_string(payload: bytes) -> str:
    """MAIN version: the 8 response bytes are the string (C-string semantics: stops at the first NUL)."""
    if len(payload) != 8:
        raise ValueError("invalid response")
    return payload.split(b"\0")[0].decode("latin-1")


def dsp_version_ok(v) -> bool:
    return make_version_string(v) == EXPECTED_DSP_VERSION


# ---- model / port name rules (static reading) -----------------------------------------------------------------
def _match(port_names, wanted):
    for i, n in enumerate(port_names):
        if n == wanted or wanted in n:          # equality or case-sensitive substring; first hit wins
            return i
    return -1


def search_device(out_port_names, in_port_names, candidates=MIDI_PORT_CANDIDATES):
    """SyncThread::searchDevice(int&, int&): returns (in_index, out_index, matched_candidate) or None."""
    for cand in candidates:
        o = _match(out_port_names, cand)
        i = _match(in_port_names, cand) if o >= 0 else -1
        if o >= 0 and i >= 0:
            return i, o, cand
    return None


def convert_to_short_model_name(name: str) -> str:
    """AGProductInfo::convertToShortModelName."""
    return name.replace("Yamaha", "").replace("MK2", "").strip()


PRODUCTS = {  # AGProductInfo property -> (modelName, midiPortName)
    "AG01": ("Yamaha AG01", "AG01"),
    "AG03mk2": ("Yamaha AG03MK2", "AG03MK2"),
    "AG06mk2": ("Yamaha AG06MK2", "AG06MK2"),
    "AG03": ("AG03", "AG03"),
    "AG06": ("AG06", "AG06"),
}


def connection_flags(model_name: str, real: bool) -> dict:
    """ConnectionWatcher::updateConnectionStatus for the current (real or demo) device model."""
    return {
        "connectedAG01": model_name == "Yamaha AG01",
        "connectedAG03": model_name in ("AG03", "Yamaha AG03MK2"),
        "connectedAG06": model_name in ("AG06", "Yamaha AG06MK2"),
        "connectedAG1st": real and model_name in FIRST_GEN_MODEL_NAMES,
        "online": real,
    }


def uses_legacy_branch(device_model_name: str) -> bool:
    """True => no foot-switch sync, legacy meter/status layout (SyncThread compares the reported name)."""
    return device_model_name in FIRST_GEN_MODEL_NAMES


def decide_after_hash(force_sync_all: bool, local_hash: bytes, device_hash: bytes) -> str:
    """connect() step 12."""
    if force_sync_all:
        return "sync_all"          # overwrite device, then rewrite hash
    if local_hash == device_hash:
        return "connected"         # nothing is sent
    return "mismatch"              # disconnect(reason 7); UI asks, then reconnects with force

package io.github.openagcontroller.core

/**
 * Composes the per-module code into the complete sync sequence. Port of reference/full_sync.py:
 * comp -> EQ bands + HPF -> on/off switches -> panel switches -> pan/levels -> reverb -> amp -> foot switch.
 */
object FullSync {
    const val compEQOnID = 75

    /** `values` are the 82 stored ints; `dirty` the ids to send (ignored when `force`). */
    fun build(values: IntArray, dirty: Set<Int>, force: Boolean, model: String): List<RascalMessage> {
        val out = ArrayList<RascalMessage>()
        val send: (RascalMessage) -> Boolean = { out.add(it); true }
        val db = ParamDB()
        values.copyInto(db.values)
        for (id in dirty) if (id > 0 && id < ParamDB.COUNT) db.dirty[id] = 9
        fun g(id: Int?): Double = values[id ?: 0] / 1000.0

        CompLevels.syncCompParams(db = db, force = force, send = send)
        for (ch in 0 until 2) {
            for (band in 0 until 5) {
                val ids = EQ.paramIDs(channel = ch, band = band)
                val all = listOfNotNull(ids.type, ids.freq, ids.gain, ids.q)
                if (!force && all.none { it in dirty }) continue
                val m = if (band == EQ.BAND_HPF)
                    EQ.eqBandMessage(channel = ch, band = band, type = null, freq = g(ids.freq))
                else
                    EQ.eqBandMessage(channel = ch, band = band, type = g(ids.type), freq = g(ids.freq), gain = g(ids.gain), q = g(ids.q))
                if (m != null) out.add(m.message)
            }
        }
        EQ.SWITCHES.forEachIndexed { i, sw ->
            if (force || sw.paramID in dirty) out.add(EQ.switchMessage(index = i, on = values[sw.paramID] != 0).message)
        }
        CompLevels.syncSwitchStates(db = db, force = force, send = send)
        CompLevels.syncPanLevels(db = db, force = force, send = send)
        val rev = HashMap<Int, Int>()
        for (id in Reverb.PARAM_IDS) rev[id] = values[id]
        out += Reverb.syncMessages(db = rev, dirtyIDs = dirty, force = force)
        val ap = AmpSim.PARAM_DB_IDS.map { AmpSim.dbToParam(values[it]) }.toIntArray()
        val ad = AmpSim.PARAM_DB_IDS.withIndex().filter { it.value in dirty }.map { it.index }.toIntArray()
        out += AmpSim.messages(params = ap, dirty = ad, force = force)
        db.dirty[CompLevels.footSwID] = if (CompLevels.footSwID in dirty) 8 else 0
        CompLevels.syncFootSwFunc(db = db, force = force, send = send, model = model)
        return out
    }
}

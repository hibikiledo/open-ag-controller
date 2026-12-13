package io.github.openagcontroller.core

/**
 * The transcendental functions the DSP maths uses, in one place.
 *
 * They are `StrictMath` (fdlibm), so results are the same on every JVM and every Android device; `Math` and
 * `kotlin.math` may use platform intrinsics that differ in the last bit.
 *
 * fdlibm is not bit-identical to the macOS libm that the Swift app and the Python reference (which produced the
 * test vectors) use: for some inputs `pow` and `tan` differ in the last bits of the double. agcheck allows that in
 * the two vector families that compare these doubles directly (`eq.design`, `comp.dbtolin`). Every family that
 * checks the fixed-point words actually sent to the mixer still matches exactly. A difference could in principle
 * move a word by 1 LSB for an input the vectors don't cover, which is far below anything audible (and the original
 * Yamaha application ran on Intel macOS, whose libm differs again). See android/README.md.
 */
object Libm {
    fun pow(x: Double, y: Double): Double = StrictMath.pow(x, y)
    fun tan(x: Double): Double = StrictMath.tan(x)
    fun cos(x: Double): Double = StrictMath.cos(x)
    fun exp(x: Double): Double = StrictMath.exp(x)
}

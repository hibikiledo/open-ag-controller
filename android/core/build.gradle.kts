// Platform-neutral core: protocol, session, parameters, scenes and DSP coefficient maths.
// Plain Kotlin/JVM with no dependencies, so the same jar runs in agcheck on a Mac and inside the Android app.
plugins {
    kotlin("jvm")
    `java-library`
}

java { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
kotlin { compilerOptions { jvmTarget.set(org.jetbrains.kotlin.gradle.dsl.JvmTarget.JVM_17) } }

// The tables and presets live once, in the Swift package. Copy them onto the classpath under agcore/.
val copyAgResources by tasks.registering(Sync::class) {
    from(rootProject.file("../app/Sources/AGCore/Resources"))
    into(layout.buildDirectory.dir("generated/agresources/agcore"))
}
sourceSets.main {
    resources.srcDir(copyAgResources.map { layout.buildDirectory.dir("generated/agresources").get() })
}

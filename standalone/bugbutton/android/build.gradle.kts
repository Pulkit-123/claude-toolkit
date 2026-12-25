plugins {
    id("com.android.library") version "9.3.3" apply false
    // AGP's built-in Kotlin would otherwise pick an older compiler than the Kotlin plugin below.
    kotlin("jvm") version "2.4.21" apply false
}

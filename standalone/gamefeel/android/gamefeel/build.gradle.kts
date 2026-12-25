plugins {
    id("com.android.library")
}

android {
    namespace = "gamefeel"
    compileSdk = 36

    defaultConfig {
        minSdk = 26
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    // No runtime libraries and no AndroidX; kotlin.test is test-only.
    testImplementation("org.jetbrains.kotlin:kotlin-test:2.4.21")
    testImplementation("org.jetbrains.kotlin:kotlin-test-junit:2.4.21")
}

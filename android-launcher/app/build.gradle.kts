plugins {
    id("com.android.application")
}

android {
    namespace = "org.luminara.launcher"
    compileSdk = 35

    defaultConfig {
        applicationId = "org.luminara.launcher"
        minSdk = 26
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    buildTypes {
        release {
            isMinifyEnabled = false
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

// Aucune dependance externe : vues Android natives uniquement.
// (evite AndroidX/Compose : build CI reproductible et leger)
dependencies {
}

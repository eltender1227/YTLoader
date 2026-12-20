plugins { id("com.android.application") }

android {
    namespace = "com.ytloader.clawd3d"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.ytloader.clawd3d"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.1"
        ndk { abiFilters += listOf("arm64-v8a", "armeabi-v7a") }
    }
    externalNativeBuild { cmake { path = file("src/main/cpp/CMakeLists.txt") } }
    buildTypes {
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

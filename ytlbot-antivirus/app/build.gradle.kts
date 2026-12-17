plugins { id("com.android.application") }

android {
    namespace = "com.ytloader.ytlbot"
    compileSdk = 34
    defaultConfig {
        applicationId = "com.ytloader.ytlbot"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0"
    }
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

dependencies { implementation("androidx.webkit:webkit:1.11.0") }

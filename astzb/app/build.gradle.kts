import java.io.File
import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

val ndkVersionName = "26.3.11579264"
val androidSdkRoot = System.getenv("ANDROID_SDK_ROOT")
    ?: System.getenv("ANDROID_HOME")
    ?: File(System.getProperty("user.home"), "Library/Android/sdk").absolutePath
val ndkDir = File(androidSdkRoot, "ndk/$ndkVersionName")
val hasUsableNdk = File(ndkDir, "source.properties").exists()
val nativeJniRoot = providers.gradleProperty("stzbNativeJniRoot").orNull?.let { File(it) }
    ?: file("../third_party/sockstun/app/src/main/jni")
val keystorePropertiesFile = rootProject.file("keystore.properties")
val keystoreProperties = Properties().apply {
    if (keystorePropertiesFile.exists()) {
        keystorePropertiesFile.inputStream().use { load(it) }
    }
}
val releaseStorePath = keystoreProperties.getProperty("storeFile")?.trim().orEmpty()
val releaseStoreFile = releaseStorePath.takeIf { it.isNotEmpty() }?.let { rootProject.file(it) }
val hasReleaseSigning =
    releaseStoreFile?.exists() == true &&
        !keystoreProperties.getProperty("storePassword").isNullOrBlank() &&
        !keystoreProperties.getProperty("keyAlias").isNullOrBlank() &&
        !keystoreProperties.getProperty("keyPassword").isNullOrBlank()

android {
    testBuildType = providers.gradleProperty("stzbTestBuildType").orElse("debug").get()
    namespace = "com.example.myapplication"
    compileSdk = 35
    buildToolsVersion = "35.0.1"
    if (hasUsableNdk) {
        ndkVersion = ndkVersionName
    }

    defaultConfig {
        applicationId = "com.local.stzb.random"
        minSdk = 33
        targetSdk = 35
        versionCode = 10100
        versionName = "1.1.0"
        buildConfigField("boolean", "PERSONAL_USE", "false")

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"

        if (hasUsableNdk) {
            ndk {
                abiFilters += listOf("armeabi-v7a", "arm64-v8a")
            }

            externalNativeBuild {
                ndkBuild {
                    arguments += listOf(
                        "APP_CFLAGS+=-DPKGNAME=hev/sockstun -ffile-prefix-map=${rootDir}=.",
                        "APP_LDFLAGS+=-Wl,--build-id=none,-z,max-page-size=16384"
                    )
                }
            }
        }
    }

    signingConfigs {
        if (hasReleaseSigning) {
            create("release") {
                storeFile = releaseStoreFile
                storePassword = keystoreProperties.getProperty("storePassword")
                keyAlias = keystoreProperties.getProperty("keyAlias")
                keyPassword = keystoreProperties.getProperty("keyPassword")
                enableV1Signing = true
                enableV2Signing = true
                enableV3Signing = true
            }
        }
    }

    buildTypes {
        create("personal") {
            initWith(getByName("debug"))
            applicationIdSuffix = ".personal"
            versionNameSuffix = "-personal"
            buildConfigField("boolean", "PERSONAL_USE", "true")
            resValue("string", "app_name", "率土助手个人版")
            matchingFallbacks += listOf("debug")
        }
        release {
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    kotlinOptions {
        jvmTarget = "11"
    }
    buildFeatures {
        compose = true
        buildConfig = true
    }
    testOptions { unitTests.isIncludeAndroidResources = true }

    if (hasUsableNdk) {
        externalNativeBuild {
            ndkBuild {
                path = File(nativeJniRoot, "Android.mk")
            }
        }
    }
}

dependencies {

    implementation(project(":battle-engine-android"))
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.appcompat)
    implementation(libs.material)
    implementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.okhttp)
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)
    testImplementation(libs.turbine)
    testImplementation(libs.json)
    testImplementation(libs.mockwebserver)
    testImplementation("org.robolectric:robolectric:4.14.1")
    testImplementation(platform(libs.androidx.compose.bom))
    testImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.uiautomator)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    debugImplementation(libs.androidx.compose.ui.tooling)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
}

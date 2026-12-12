// Top-level build file. Plugin versions are declared here and applied per-module.
// (Previously referenced a `libs.versions.toml` catalog that did not exist, which
// broke configuration; declared explicitly instead.)
plugins {
    id("com.android.application") version "8.5.2" apply false
    id("org.jetbrains.kotlin.android") version "1.9.10" apply false
    id("com.google.devtools.ksp") version "1.9.10-1.0.13" apply false
}

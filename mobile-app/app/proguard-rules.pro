# Add project specific ProGuard rules here.
# You can control the set of applied configuration files using the
# proguardFiles setting in build.gradle.
#
# For more details, see
#   http://developer.android.com/guide/developing/tools/proguard.html

# If your project uses WebView with JS, uncomment the following
# and specify the fully qualified class name to the JavaScript interface
# class:
#-keepclassmembers class fqcn.of.javascript.interface.for.webview {
#   public *;
#}

# Uncomment this to preserve the line number information for
# debugging stack traces.
#-keepattributes SourceFile,LineNumberTable

# If you keep the line number information, uncomment this to
# hide the original source file name.
#-renamesourcefileattribute SourceFile

# Keep data classes
-keep class com.zeelin.xianyu.data.model.** { *; }

# Keep Room entities
-keep class * extends androidx.room.RoomDatabase
-keep @androidx.room.Entity class *
-dontwarn androidx.room.paging.**

# Keep Gson classes
-keepattributes Signature
-keepattributes *Annotation*
-dontwarn sun.misc.**
-keep class com.google.gson.** { *; }
-keep class * implements com.google.gson.TypeAdapter
-keep class * implements com.google.gson.TypeAdapterFactory
-keep class * implements com.google.gson.JsonSerializer
-keep class * implements com.google.gson.JsonDeserializer

# Keep OkHttp and Retrofit
-keepattributes Signature
-keepattributes Exceptions
-keepattributes InnerClasses
-dontwarn okhttp3.**
-dontwarn retrofit2.**

# Keep Hilt generated classes
-keep class dagger.hilt.** { *; }
-keep class javax.inject.** { *; }
-keep class * extends dagger.hilt.android.internal.managers.ViewComponentManager$FragmentContextWrapper { *; }

# Keep Timber
-keep class timber.log.Timber { *; }
-keep class timber.log.Timber$* { *; }

# Keep AccessibilityService
-keep class com.zeelin.xianyu.service.** { *; }

# Ziti JVM SDK uses java.net.http (provided by desugaring)
-dontwarn java.net.http.**
-keep class java.net.http.** { *; }

# Ziti SDK optional deps
-dontwarn javax.validation.**
-dontwarn org.openapitools.jackson.nullable.**

# BouncyCastle (used for manual enrollment CSR generation)
-keep class org.bouncycastle.pkcs.** { *; }
-keep class org.bouncycastle.operator.** { *; }
-keep class org.bouncycastle.asn1.x500.X500Name { *; }
-keep class org.bouncycastle.asn1.x509.SubjectPublicKeyInfo { *; }
-dontwarn org.bouncycastle.**

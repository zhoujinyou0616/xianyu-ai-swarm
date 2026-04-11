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

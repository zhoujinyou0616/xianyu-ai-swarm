package timber.log

import android.util.Log

/**
 * Simple Timber implementation for the project.
 * In production, use the actual Timber library.
 */
object Timber {

    enum class Level {
        VERBOSE,
        DEBUG,
        INFO,
        WARN,
        ERROR
    }

    fun d(message: String) {
        Log.d("XianyuCompanion", message)
    }

    fun d(tag: String, message: String) {
        Log.d(tag, message)
    }

    fun i(message: String) {
        Log.i("XianyuCompanion", message)
    }

    fun w(message: String) {
        Log.w("XianyuCompanion", message)
    }

    fun e(message: String) {
        Log.e("XianyuCompanion", message)
    }

    fun e(t: Throwable, message: String) {
        Log.e("XianyuCompanion", message, t)
    }

    fun e(tag: String, t: Throwable, message: String) {
        Log.e(tag, message, t)
    }

    fun plant(tree: Tree?) {
        // No-op for simple implementation
    }

    interface Tree {
        fun d(message: String) {}
        fun i(message: String) {}
        fun w(message: String) {}
        fun e(message: String) {}
    }
}

package com.zeelin.xianyu

import android.app.Application
import dagger.hilt.android.HiltAndroidApp

@HiltAndroidApp
class XianyuApplication : Application() {

    override fun onCreate() {
        super.onCreate()
        instance = this
    }

    companion object {
        lateinit var instance: XianyuApplication
            private set
    }
}

package com.iaa.userapp

import android.app.Application
import dagger.hilt.android.HiltAndroidApp
import timber.log.Timber

/**
 * Application class for IAA Air Quality.
 * Initializes Hilt DI and Timber logging.
 *
 * Developed by Mr. Suhas Devmane, COMSC, Cardiff, UK
 */
@HiltAndroidApp
class IAAApplication : Application() {

    override fun onCreate() {
        super.onCreate()

        // Plant Timber debug tree only in debug builds
        if (BuildConfig.DEBUG) {
            Timber.plant(Timber.DebugTree())
        }
    }
}

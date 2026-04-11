package com.zeelin.xianyu.util

import android.content.Context
import android.content.Intent
import android.net.Uri
import timber.log.Timber

object DeepLinkHelper {

    private const val XIANYU_PACKAGE = "com.taobao.idlefish"
    private const val XIANYU_SCHEME = "taobao"

    fun openXianyuChat(context: Context, userId: String?) {
        try {
            val intent = Intent().apply {
                setPackage(XIANYU_PACKAGE)
                action = Intent.ACTION_VIEW
                data = Uri.parse("taobao://wireless.ugcItemDetail?id=$userId")
                flags = Intent.FLAG_ACTIVITY_NEW_TASK
            }

            if (intent.resolveActivity(context.packageManager) != null) {
                context.startActivity(intent)
                Timber.d("Opened Xianyu chat for user: $userId")
            } else {
                Timber.w("Could not resolve Xianyu app")
                openXianyuApp(context)
            }
        } catch (e: Exception) {
            Timber.e(e, "Failed to open Xianyu chat")
            openXianyuApp(context)
        }
    }

    fun openXianyuProduct(context: Context, productId: String) {
        try {
            val intent = Intent().apply {
                setPackage(XIANYU_PACKAGE)
                action = Intent.ACTION_VIEW
                data = Uri.parse("taobao://item?id=$productId")
                flags = Intent.FLAG_ACTIVITY_NEW_TASK
            }

            if (intent.resolveActivity(context.packageManager) != null) {
                context.startActivity(intent)
                Timber.d("Opened Xianyu product: $productId")
            } else {
                openXianyuApp(context)
            }
        } catch (e: Exception) {
            Timber.e(e, "Failed to open Xianyu product")
            openXianyuApp(context)
        }
    }

    fun openXianyuPublish(context: Context) {
        try {
            val intent = Intent().apply {
                setPackage(XIANYU_PACKAGE)
                action = Intent.ACTION_MAIN
                addCategory(Intent.CATEGORY_LAUNCHER)
                flags = Intent.FLAG_ACTIVITY_NEW_TASK
                // This might need adjustment based on actual Xianyu deep link structure
                putExtra("goto_publish", true)
            }

            if (intent.resolveActivity(context.packageManager) != null) {
                context.startActivity(intent)
                Timber.d("Opened Xianyu publish screen")
            } else {
                Timber.w("Could not open Xianyu publish screen")
                openXianyuApp(context)
            }
        } catch (e: Exception) {
            Timber.e(e, "Failed to open Xianyu publish")
            openXianyuApp(context)
        }
    }

    fun openXianyuApp(context: Context) {
        try {
            val intent = context.packageManager.getLaunchIntentForPackage(XIANYU_PACKAGE)
            intent?.let {
                it.flags = Intent.FLAG_ACTIVITY_NEW_TASK
                context.startActivity(it)
                Timber.d("Opened Xianyu app")
            }
        } catch (e: Exception) {
            Timber.e(e, "Failed to open Xianyu app")
        }
    }

    fun isXianyuInstalled(context: Context): Boolean {
        return try {
            context.packageManager.getPackageInfo(XIANYU_PACKAGE, 0)
            true
        } catch (e: Exception) {
            false
        }
    }
}

package com.vyoma.blackout.service

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import com.vyoma.blackout.engine.TransferQueueManager

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action == Intent.ACTION_BOOT_COMPLETED) {
            // Do NOT start a dataSync foreground service directly from BOOT_COMPLETED —
            // Android 12+ throws ForegroundServiceStartNotAllowedException for that.
            // Instead nudge the queue manager, which will resume pending transfers as
            // soon as connectivity/reachability allows (and its own network callback
            // keeps retrying). Wrapped defensively so boot can never crash the app.
            try {
                TransferQueueManager.kick(context.applicationContext)
            } catch (_: Exception) {
            }
        }
    }
}

package com.vyoma.blackout.service

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.net.wifi.WifiManager
import android.os.Build
import android.os.IBinder
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import com.vyoma.blackout.engine.TransferQueueManager
import java.util.concurrent.TimeUnit

class SeedingForegroundService : Service() {

    private val CHANNEL_ID = "blackout_seeding_channel"
    private lateinit var wifiLock: WifiManager.WifiLock
    private lateinit var wakeLock: PowerManager.WakeLock
    private var networkReceiver: NetworkChangeReceiver? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()

        // Resume the queue automatically whenever connectivity returns.
        networkReceiver = NetworkChangeReceiver(applicationContext).also { it.register() }

        // Acquire WifiLock to prevent WiFi radio from sleeping
        val wifiManager = applicationContext.getSystemService(Context.WIFI_SERVICE) as WifiManager
        wifiLock = wifiManager.createWifiLock(
            WifiManager.WIFI_MODE_FULL_HIGH_PERF,
            "ProjectBlackout::SeedingWifiLock"
        )
        wifiLock.setReferenceCounted(false)

        // Acquire Partial WakeLock to keep CPU running
        val powerManager = getSystemService(Context.POWER_SERVICE) as PowerManager
        wakeLock = powerManager.newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK,
            "ProjectBlackout::SeedingWakeLock"
        )
        wakeLock.setReferenceCounted(false)
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val title = intent?.getStringExtra("title") ?: "Video Transfer"

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("BLACKOUT Seeding Active")
            .setContentText("Seeding '$title' to Desktop Receiver...")
            .setSmallIcon(android.R.drawable.stat_sys_upload)
            .setOngoing(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .build()

        startForeground(1001, notification)

        // Acquire locks AFTER starting foreground service
        if (!wifiLock.isHeld) wifiLock.acquire()
        if (!wakeLock.isHeld) wakeLock.acquire(TimeUnit.HOURS.toMillis(6))

        // Actively drive the outbound transfer queue while we're foregrounded.
        TransferQueueManager.kick(applicationContext)

        return START_STICKY
    }

    override fun onDestroy() {
        // ALWAYS release locks in onDestroy
        try { networkReceiver?.unregister() } catch (_: Exception) {}
        if (wifiLock.isHeld) wifiLock.release()
        if (wakeLock.isHeld) wakeLock.release()
        super.onDestroy()
    }

    override fun onBind(intent: Intent?): IBinder? = null

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "PROJECT BLACKOUT Seeding Service",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(NotificationManager::class.java)
            manager?.createNotificationChannel(channel)
        }
    }
}

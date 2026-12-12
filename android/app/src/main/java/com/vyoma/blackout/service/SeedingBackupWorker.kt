package com.vyoma.blackout.service

import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.work.Worker
import androidx.work.WorkerParameters

class SeedingBackupWorker(
    private val context: Context,
    workerParams: WorkerParameters
) : Worker(context, workerParams) {

    override fun doWork(): Result {
        val serviceIntent = Intent(context, SeedingForegroundService::class.java).apply {
            action = "START_SEEDING"
            putExtra("title", "Periodic Vitality Restore")
        }
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                context.startForegroundService(serviceIntent)
            } else {
                context.startService(serviceIntent)
            }
            return Result.success()
        } catch (e: Exception) {
            return Result.retry()
        }
    }
}

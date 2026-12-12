package com.vyoma.blackout.engine

import android.content.Context
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.net.Uri
import com.vyoma.blackout.db.AppDatabase
import com.vyoma.blackout.db.TransferRecord
import com.vyoma.blackout.utils.FileResolver
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.launch
import java.io.File
import java.net.InetSocketAddress
import java.net.Socket
import java.util.UUID
import java.util.concurrent.atomic.AtomicBoolean

/**
 * Drives the outbound transfer queue. Users can queue multiple videos; this
 * manager processes them one at a time:
 *
 *   * If there's no network, or the paired PC can't be reached, the item is left
 *     as WAITING_FOR_NETWORK (the UI shows "Waiting for internet…").
 *   * When reachable, the video is bundled and streamed in chunks via
 *     TransferClient, which itself resumes across drops. Progress is persisted.
 *   * On success the item becomes COMPLETED; a recoverable failure drops it back
 *     to WAITING_FOR_NETWORK so a later kick() (e.g. from NetworkChangeReceiver)
 *     retries it.
 *
 * Statuses: QUEUED | WAITING_FOR_NETWORK | SENDING | COMPLETED | FAILED
 */
object TransferQueueManager {

    private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val processing = AtomicBoolean(false)

    fun observeQueue(context: Context): Flow<List<TransferRecord>> =
        AppDatabase.getDatabase(context.applicationContext).transferDao().observeAll()

    fun enqueue(context: Context, records: List<TransferRecord>) {
        val appCtx = context.applicationContext
        scope.launch {
            val dao = AppDatabase.getDatabase(appCtx).transferDao()
            records.forEach { dao.upsert(it) }
            kick(appCtx)
        }
    }

    /** Attempt to make progress on the queue. Safe to call repeatedly / concurrently. */
    fun kick(context: Context) {
        val appCtx = context.applicationContext
        if (!processing.compareAndSet(false, true)) return
        scope.launch {
            try {
                val dao = AppDatabase.getDatabase(appCtx).transferDao()
                val pairing = PairingClient(appCtx)

                if (!pairing.isPaired()) {
                    dao.getPending().forEach { dao.updateStatus(it.transferId, "WAITING_FOR_NETWORK") }
                    return@launch
                }
                val ip = pairing.getPairedIp() ?: return@launch
                val port = pairing.getPairedPort()
                val key = pairing.getPairedSecret() ?: return@launch
                val deviceId = deviceId(appCtx)

                var pending = dao.getPending()
                while (pending.isNotEmpty()) {
                    for (item in pending) {
                        if (!hasNetwork(appCtx) || !pcReachable(ip, port)) {
                            dao.updateStatus(item.transferId, "WAITING_FOR_NETWORK")
                            continue
                        }
                        sendOne(appCtx, item, ip, port, key, deviceId)
                    }
                    val next = dao.getPending()
                    // Stop if the only thing left is blocked on connectivity.
                    if (next.isEmpty() || next.all { it.status == "WAITING_FOR_NETWORK" }) break
                    pending = next
                }
            } catch (_: Exception) {
                // best-effort; a later kick() will retry
            } finally {
                processing.set(false)
            }
        }
    }

    private suspend fun sendOne(
        context: Context, item: TransferRecord,
        ip: String, port: Int, key: String, deviceId: String
    ) {
        val dao = AppDatabase.getDatabase(context).transferDao()
        try {
            dao.updateProgress(item.transferId, "SENDING", 0f, 0)

            val srcFile = FileResolver.resolveToFile(context, Uri.parse(item.videoUri))
            val bundleDir = File(context.cacheDir, "bundles").apply { mkdirs() }
            val bundle = File(bundleDir, "${item.transferId}.blackout")

            val creator = TorrentCreator()
            val meta = creator.buildMetadata(
                item.title,
                item.description,
                item.tags.split(",").map { it.trim() }.filter { it.isNotEmpty() },
                item.platformTargets.split(",").map { it.trim() }.filter { it.isNotEmpty() }
            )
            if (!creator.createBundle(srcFile, meta, bundle)) {
                dao.updateStatus(item.transferId, "FAILED")
                return
            }

            val client = TransferClient(ip, port, deviceId, key)
            val result = client.sendFile(
                bundle, meta, item.transferId,
                onProgress = { sent, total ->
                    val pct = if (total > 0) sent.toFloat() / total else 0f
                    scope.launch { dao.updateProgress(item.transferId, "SENDING", pct, 0) }
                }
            )

            if (result.success) {
                dao.updateProgress(item.transferId, "COMPLETED", 1f, bundle.length())
            } else {
                // Recoverable — leave it queued for the next connectivity window.
                dao.updateStatus(item.transferId, "WAITING_FOR_NETWORK")
            }
            bundle.delete()
        } catch (e: Exception) {
            dao.updateStatus(item.transferId, "WAITING_FOR_NETWORK")
        }
    }

    // ------------------------------------------------------------- helpers
    private fun hasNetwork(context: Context): Boolean {
        val cm = context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val net = cm.activeNetwork ?: return false
        val caps = cm.getNetworkCapabilities(net) ?: return false
        // Local-only Wi-Fi (no internet) still counts — the PC may be on the LAN.
        return caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) ||
            caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET) ||
            caps.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
    }

    private fun pcReachable(ip: String, port: Int): Boolean = try {
        Socket().use { it.connect(InetSocketAddress(ip, port), 3000); true }
    } catch (e: Exception) {
        false
    }

    fun deviceId(context: Context): String {
        val prefs = context.getSharedPreferences("blackout_app_prefs", Context.MODE_PRIVATE)
        var id = prefs.getString("device_id", null)
        if (id == null) {
            id = "android-" + UUID.randomUUID().toString().take(12)
            prefs.edit().putString("device_id", id).apply()
        }
        return id
    }
}

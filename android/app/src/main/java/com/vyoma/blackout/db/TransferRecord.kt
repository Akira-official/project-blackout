package com.vyoma.blackout.db

import androidx.room.Entity
import androidx.room.PrimaryKey

/**
 * One queued outbound transfer. Persisted so the queue survives process death and
 * can resume when connectivity returns.
 *
 * status: QUEUED | WAITING_FOR_NETWORK | SENDING | COMPLETED | FAILED
 */
@Entity(tableName = "transfer_queue")
data class TransferRecord(
    @PrimaryKey val transferId: String,
    val title: String,
    val description: String = "",
    val tags: String = "",                       // comma-separated
    val platformTargets: String = "youtube,instagram",
    val videoUri: String,
    val fileName: String = "",
    val fileSizeBytes: Long = 0,
    val createdAt: Long = System.currentTimeMillis(),
    val status: String = "QUEUED",
    val progress: Float = 0f,
    val bytesSent: Long = 0
)

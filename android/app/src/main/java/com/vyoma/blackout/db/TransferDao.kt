package com.vyoma.blackout.db

import androidx.room.*
import kotlinx.coroutines.flow.Flow

@Dao
interface TransferDao {

    @Query("SELECT * FROM transfer_queue ORDER BY createdAt DESC")
    fun observeAll(): Flow<List<TransferRecord>>

    @Query("SELECT * FROM transfer_queue WHERE status IN ('QUEUED','WAITING_FOR_NETWORK','SENDING') ORDER BY createdAt ASC")
    suspend fun getPending(): List<TransferRecord>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(record: TransferRecord)

    @Query("UPDATE transfer_queue SET status = :status WHERE transferId = :id")
    suspend fun updateStatus(id: String, status: String)

    @Query("UPDATE transfer_queue SET status = :status, progress = :progress, bytesSent = :bytesSent WHERE transferId = :id")
    suspend fun updateProgress(id: String, status: String, progress: Float, bytesSent: Long)

    @Delete
    suspend fun delete(record: TransferRecord)
}

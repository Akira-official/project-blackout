package com.vyoma.blackout.data.model

import java.util.UUID

data class MediaTransfer(
    val id: String = UUID.randomUUID().toString(),
    val title: String,
    val description: String,
    val tags: List<String>,
    val videoUri: String,
    val targetPlatforms: List<String> = listOf("youtube", "instagram"),
    val status: String = "QUEUED",
    val progress: Float = 0f,
    val timestamp: Long = System.currentTimeMillis()
)

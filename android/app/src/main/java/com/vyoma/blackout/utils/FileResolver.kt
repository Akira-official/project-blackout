package com.vyoma.blackout.utils

import android.content.Context
import android.net.Uri
import android.os.StatFs
import android.provider.OpenableColumns
import java.io.File
import java.io.IOException

class InsufficientStorageException(message: String) : IOException(message)

object FileResolver {

    fun resolveToFile(context: Context, uri: Uri): File {
        // Step 1: Direct file path
        if (uri.scheme == "file" && uri.path != null) {
            return File(uri.path!!)
        }

        // Step 2: Check free storage before copying content URIs
        val fileSize = getFileSizeFromUri(context, uri)
        val cacheDir = File(context.cacheDir, "blackout_uploads")
        cacheDir.mkdirs()

        if (fileSize > 0) {
            val stat = StatFs(cacheDir.absolutePath)
            val availableBytes = stat.availableBlocksLong * stat.blockSizeLong
            val requiredBytes = (fileSize * 1.1).toLong() // 110% of file size buffer

            if (availableBytes < requiredBytes) {
                val availableMB = availableBytes / (1024 * 1024)
                val requiredMB = requiredBytes / (1024 * 1024)
                throw InsufficientStorageException(
                    "Not enough storage to prepare video for transfer.\n" +
                    "Available: ${availableMB}MB | Required: ${requiredMB}MB\n" +
                    "Free up space and try again."
                )
            }
        }

        // Step 3: Execute copy via ContentResolver stream
        val fileName = getFileNameFromUri(context, uri) ?: "video_${System.currentTimeMillis()}.mp4"
        val targetFile = File(cacheDir, fileName)

        context.contentResolver.openInputStream(uri)?.use { input ->
            targetFile.outputStream().use { output ->
                val bytesCopied = input.copyTo(output)
                if (bytesCopied == 0L) {
                    throw IOException("File copy produced empty 0-byte file.")
                }
            }
        } ?: throw IOException("Cannot open content URI: $uri")

        // Step 4: Verify copy completeness against expected size
        if (fileSize > 0 && targetFile.length() != fileSize) {
            throw IOException("File copy incomplete: expected $fileSize bytes, copied ${targetFile.length()} bytes.")
        }

        return targetFile
    }

    private fun getFileNameFromUri(context: Context, uri: Uri): String? {
        var name: String? = null
        if (uri.scheme == "content") {
            val cursor = context.contentResolver.query(uri, null, null, null, null)
            cursor?.use {
                if (it.moveToFirst()) {
                    val index = it.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                    if (index != -1) name = it.getString(index)
                }
            }
        }
        return name
    }

    private fun getFileSizeFromUri(context: Context, uri: Uri): Long {
        var size: Long = -1
        if (uri.scheme == "content") {
            val cursor = context.contentResolver.query(uri, null, null, null, null)
            cursor?.use {
                if (it.moveToFirst()) {
                    val index = it.getColumnIndex(OpenableColumns.SIZE)
                    if (index != -1) size = it.getLong(index)
                }
            }
        }
        return size
    }
}

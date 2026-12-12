package com.vyoma.blackout.engine

import org.json.JSONArray
import org.json.JSONObject
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream
import java.security.MessageDigest
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

/**
 * Packages a video + metadata into a real, interoperable ".blackout" bundle.
 *
 * The format is a plain ZIP that the desktop receiver's `torrent_bundle.py`
 * extracts and verifies:
 *
 *   manifest.json          {schema, video_name, video_sha256, size_bytes, created_at}
 *   metadata.json          {title, description, tags, platform_targets, timestamp}
 *   video/<video_name>     the raw video bytes
 *
 * (Replaces the previous placeholder string payload, which the receiver could
 * not actually unpack.)
 */
class TorrentCreator {

    companion object {
        const val BUNDLE_SCHEMA_VERSION = 1
        const val MANIFEST_NAME = "manifest.json"
        const val METADATA_NAME = "metadata.json"
        const val VIDEO_DIR = "video"
    }

    fun buildMetadata(
        title: String,
        description: String,
        tags: List<String>,
        platforms: List<String>
    ): JSONObject = JSONObject().apply {
        put("title", title)
        put("description", description)
        put("tags", JSONArray(tags))
        put("platform_targets", JSONArray(platforms))
        put("timestamp", System.currentTimeMillis())
    }

    /** @deprecated write the bundle directly; kept for callers needing a sidecar file. */
    fun createMetadataFile(
        outputDir: File,
        baseName: String,
        title: String,
        description: String,
        tags: List<String>,
        platforms: List<String>
    ): File {
        val metaFile = File(outputDir, "${baseName}_metadata.json")
        FileOutputStream(metaFile).use { out ->
            out.write(buildMetadata(title, description, tags, platforms).toString(2).toByteArray(Charsets.UTF_8))
        }
        return metaFile
    }

    /**
     * Creates the ZIP bundle. Returns true on success. The bundle's manifest
     * embeds the SHA-256 of the video so the receiver can verify integrity.
     */
    fun createBundle(videoFile: File, metadata: JSONObject, outputBundle: File): Boolean {
        return try {
            val videoSha = sha256Hex(videoFile)
            val manifest = JSONObject().apply {
                put("schema", BUNDLE_SCHEMA_VERSION)
                put("video_name", videoFile.name)
                put("video_sha256", videoSha)
                put("size_bytes", videoFile.length())
                put("created_at", isoUtcNow())
            }

            ZipOutputStream(FileOutputStream(outputBundle)).use { zos ->
                // DEFLATED (default) — the receiver reads entries regardless of method.
                writeEntry(zos, MANIFEST_NAME, manifest.toString(2).toByteArray(Charsets.UTF_8))
                writeEntry(zos, METADATA_NAME, metadata.toString(2).toByteArray(Charsets.UTF_8))

                zos.putNextEntry(ZipEntry("$VIDEO_DIR/${videoFile.name}"))
                FileInputStream(videoFile).use { input ->
                    val buf = ByteArray(1 shl 16)
                    while (true) {
                        val n = input.read(buf)
                        if (n < 0) break
                        zos.write(buf, 0, n)
                    }
                }
                zos.closeEntry()
            }
            true
        } catch (e: Exception) {
            false
        }
    }

    private fun writeEntry(zos: ZipOutputStream, name: String, bytes: ByteArray) {
        zos.putNextEntry(ZipEntry(name))
        zos.write(bytes)
        zos.closeEntry()
    }

    fun sha256Hex(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        FileInputStream(file).use { input ->
            val buf = ByteArray(1 shl 20)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun isoUtcNow(): String {
        val fmt = java.text.SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss'Z'", java.util.Locale.US)
        fmt.timeZone = java.util.TimeZone.getTimeZone("UTC")
        return fmt.format(java.util.Date())
    }
}

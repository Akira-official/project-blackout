package com.vyoma.blackout.engine

import android.util.Base64
import org.json.JSONObject
import java.io.BufferedReader
import java.io.File
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.io.RandomAccessFile
import java.net.InetSocketAddress
import java.net.Socket
import java.security.MessageDigest
import javax.crypto.Mac
import javax.crypto.spec.SecretKeySpec
import kotlin.math.ceil
import kotlin.math.min

/**
 * Chunked, resumable sender — the Android counterpart to the desktop
 * `transfer_client.py`. Delivers a file over the newline-JSON TCP protocol and
 * survives the link dropping: on failure it reconnects (with backoff — the
 * "waiting for internet" state) and asks the receiver where to resume, then
 * continues sending only the missing chunks. The receiver verifies the whole
 * file's SHA-256 before accepting it.
 *
 * Protocol (one JSON object per line, UTF-8):
 *   -> transfer_init {device_id, transfer_id, file_name, file_size, chunk_size,
 *                     total_chunks, sha256, signature, metadata}
 *   <- {status:"ready", resume_from}
 *   -> chunk {transfer_id, index, sha256, data(base64)}
 *   <- {status:"ack", next} | {status:"resend", expected}
 *   -> transfer_complete {transfer_id}
 *   <- {status:"completed", job_id} | {status:"error", ...}
 */
class TransferClient(
    private val host: String,
    private val port: Int,
    private val deviceId: String,
    private val sharedKey: String,
    private val connectTimeoutMs: Int = 5000
) {

    data class Result(val success: Boolean, val message: String, val jobId: String? = null)

    private class Conn(val socket: Socket, val writer: OutputStreamWriter, val reader: BufferedReader)

    fun sendFile(
        videoFile: File,
        metadata: JSONObject,
        transferId: String,
        chunkSize: Int = 512 * 1024,
        maxAttempts: Int = 20,
        backoffMs: Long = 300,
        onProgress: ((Int, Int) -> Unit)? = null
    ): Result {
        val fileSize = videoFile.length()
        val totalChunks = maxOf(1, ceil(fileSize.toDouble() / chunkSize).toInt())
        val fileSha = sha256File(videoFile)
        val signature = hmacHex(sharedKey, "$transferId:$fileSha")

        var attempt = 0
        while (attempt < maxAttempts) {
            attempt++
            var conn: Conn? = null
            try {
                conn = open()

                val init = rpc(conn, JSONObject().apply {
                    put("action", "transfer_init")
                    put("device_id", deviceId)
                    put("transfer_id", transferId)
                    put("file_name", videoFile.name)
                    put("file_size", fileSize)
                    put("chunk_size", chunkSize)
                    put("total_chunks", totalChunks)
                    put("sha256", fileSha)
                    put("signature", signature)
                    put("metadata", metadata)
                })
                if (init.optString("status") != "ready") {
                    return Result(false, init.optString("message", "Transfer rejected"))
                }

                var index = init.optInt("resume_from", 0)
                RandomAccessFile(videoFile, "r").use { raf ->
                    while (index < totalChunks) {
                        val offset = index.toLong() * chunkSize
                        raf.seek(offset)
                        val toRead = min(chunkSize.toLong(), fileSize - offset).toInt()
                        val buf = ByteArray(toRead)
                        raf.readFully(buf)

                        val resp = rpc(conn, JSONObject().apply {
                            put("action", "chunk")
                            put("transfer_id", transferId)
                            put("index", index)
                            put("sha256", sha256Bytes(buf))
                            put("data", Base64.encodeToString(buf, Base64.NO_WRAP))
                        })
                        when (resp.optString("status")) {
                            "resend" -> { index = resp.optInt("expected", index); continue }
                            "ack" -> {
                                index = resp.optInt("next", index + 1)
                                onProgress?.invoke(index, totalChunks)
                            }
                            else -> throw java.io.IOException(resp.optString("message", "chunk rejected"))
                        }
                    }
                }

                val done = rpc(conn, JSONObject().apply {
                    put("action", "transfer_complete")
                    put("transfer_id", transferId)
                })
                if (done.optString("status") == "completed") {
                    val jobId = if (done.has("job_id")) done.getString("job_id") else null
                    return Result(true, "Transfer complete", jobId)
                }
                // Incomplete/hash issue reported — reconnect and let init resume us.
                throw java.io.IOException(done.optString("message", "completion failed"))
            } catch (e: Exception) {
                // Link/transfer error — wait ("waiting for internet") and resume.
                try { Thread.sleep(backoffMs * attempt) } catch (_: InterruptedException) {}
            } finally {
                try { conn?.socket?.close() } catch (_: Exception) {}
            }
        }
        return Result(false, "Transfer failed after $maxAttempts attempts")
    }

    private fun open(): Conn {
        val socket = Socket()
        socket.connect(InetSocketAddress(host, port), connectTimeoutMs)
        return Conn(
            socket,
            OutputStreamWriter(socket.outputStream, Charsets.UTF_8),
            BufferedReader(InputStreamReader(socket.inputStream, Charsets.UTF_8))
        )
    }

    private fun rpc(conn: Conn, obj: JSONObject): JSONObject {
        conn.writer.write(obj.toString())
        conn.writer.write("\n")
        conn.writer.flush()
        val line = conn.reader.readLine() ?: throw java.io.IOException("Server closed connection")
        return JSONObject(line)
    }

    private fun sha256Bytes(data: ByteArray): String {
        val d = MessageDigest.getInstance("SHA-256").digest(data)
        return d.joinToString("") { "%02x".format(it) }
    }

    private fun sha256File(file: File): String {
        val digest = MessageDigest.getInstance("SHA-256")
        file.inputStream().use { input ->
            val buf = ByteArray(1 shl 20)
            while (true) {
                val n = input.read(buf)
                if (n < 0) break
                digest.update(buf, 0, n)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }

    private fun hmacHex(key: String, message: String): String {
        val mac = Mac.getInstance("HmacSHA256")
        mac.init(SecretKeySpec(key.toByteArray(Charsets.UTF_8), "HmacSHA256"))
        val out = mac.doFinal(message.toByteArray(Charsets.UTF_8))
        return out.joinToString("") { "%02x".format(it) }
    }
}

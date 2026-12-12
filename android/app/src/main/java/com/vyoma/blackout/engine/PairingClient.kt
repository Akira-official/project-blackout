package com.vyoma.blackout.engine

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.InetSocketAddress
import java.net.Socket

class PairingClient(private val context: Context) {

    private val masterKey = MasterKey.Builder(context)
        .setKeyScheme(MasterKey.KeyScheme.AES256_GCM)
        .build()

    private val securePrefs = EncryptedSharedPreferences.create(
        context,
        "blackout_secure_prefs",
        masterKey,
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM
    )

    fun parseQrCodePayload(qrString: String): JSONObject? {
        return try {
            JSONObject(qrString)
        } catch (e: Exception) {
            null
        }
    }

    fun executeHandshake(
        ip: String,
        port: Int,
        secret: String,
        pin: String,
        deviceId: String,
        deviceName: String
    ): Pair<Boolean, String> {
        return try {
            val socket = Socket()
            socket.connect(InetSocketAddress(ip, port), 5000)

            val writer = OutputStreamWriter(socket.outputStream)
            val reader = BufferedReader(InputStreamReader(socket.inputStream))

            val payload = JSONObject().apply {
                put("action", "pair")
                put("device_id", deviceId)
                put("device_name", deviceName)
                put("secret", secret)
                put("pin", pin)
            }

            writer.write(payload.toString() + "\n")
            writer.flush()

            val responseStr = reader.readLine()
            socket.close()

            if (responseStr != null) {
                val respJson = JSONObject(responseStr)
                if (respJson.optString("status") == "success") {
                    savePairedDesktopInfo(ip, port, secret)
                    Pair(true, respJson.optString("message", "Pairing Successful"))
                } else {
                    Pair(false, respJson.optString("message", "Pairing Rejected"))
                }
            } else {
                Pair(false, "No response from PC")
            }
        } catch (e: Exception) {
            Pair(false, e.localizedMessage ?: "Connection Timeout")
        }
    }

    fun savePairedDesktopInfo(ip: String, port: Int, secret: String) {
        securePrefs.edit().apply {
            putString("desktop_ip", ip)
            putInt("desktop_port", port)
            putString("desktop_secret", secret)
            putBoolean("is_paired", true)
            apply()
        }
    }

    fun getPairedIp(): String? = securePrefs.getString("desktop_ip", null)
    fun getPairedPort(): Int = securePrefs.getInt("desktop_port", 51413)
    fun getPairedSecret(): String? = securePrefs.getString("desktop_secret", null)
    fun isPaired(): Boolean = securePrefs.getBoolean("is_paired", false)
}

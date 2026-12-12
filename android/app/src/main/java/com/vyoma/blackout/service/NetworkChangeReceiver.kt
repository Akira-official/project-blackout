package com.vyoma.blackout.service

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import com.vyoma.blackout.engine.PairingClient
import com.vyoma.blackout.engine.TransferQueueManager
import java.net.InetSocketAddress
import java.net.Socket

class NetworkChangeReceiver(
    private val context: Context,
    private val onUnreachable: () -> Unit = {}
) {

    private val connectivityManager =
        context.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
    private val pairingClient = PairingClient(context)

    private val networkCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            // Connectivity returned — resume any queued/waiting transfers.
            TransferQueueManager.kick(context)

            val ip = pairingClient.getPairedIp()
            val port = pairingClient.getPairedPort()
            if (ip != null && pairingClient.isPaired()) {
                Thread {
                    if (!testPcReachability(ip, port)) {
                        onUnreachable()
                    }
                }.start()
            }
        }
    }

    fun register() {
        try {
            connectivityManager.registerDefaultNetworkCallback(networkCallback)
        } catch (e: Exception) {
            // Callback registration fallback
        }
    }

    fun unregister() {
        try {
            connectivityManager.unregisterNetworkCallback(networkCallback)
        } catch (e: Exception) {
            // Callback unregistration fallback
        }
    }

    private fun testPcReachability(ip: String, port: Int): Boolean {
        return try {
            val socket = Socket()
            socket.connect(InetSocketAddress(ip, port), 3000)
            socket.close()
            true
        } catch (e: Exception) {
            false
        }
    }
}

package com.vyoma.blackout

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.OpenableColumns
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import com.vyoma.blackout.db.TransferRecord
import com.vyoma.blackout.engine.PairingClient
import com.vyoma.blackout.engine.TransferQueueManager
import com.vyoma.blackout.service.SeedingForegroundService
import com.vyoma.blackout.ui.QrScanner
import kotlin.concurrent.thread

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val prefs = getSharedPreferences("blackout_app_prefs", Context.MODE_PRIVATE)
        val showOnboarding = prefs.getBoolean("show_onboarding", true)

        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize(), color = Color(0xFF0F172A)) {
                    var onboardingActive by remember { mutableStateOf(showOnboarding) }
                    if (onboardingActive) {
                        OnboardingCarousel(onFinished = {
                            prefs.edit().putBoolean("show_onboarding", false).apply()
                            onboardingActive = false
                        })
                    } else {
                        MainAppLayout()
                    }
                }
            }
        }
    }
}

@Composable
fun OnboardingCarousel(onFinished: () -> Unit) {
    var step by remember { mutableStateOf(0) }
    val titles = listOf("Send videos from anywhere", "Automatic publishing", "Private & secure")
    val subtitles = listOf(
        "Even with 2G. Even with no internet at home.",
        "Your PC handles YouTube & Instagram uploads while you're away.",
        "Pair once. No cloud accounts. Your data stays yours."
    )
    Column(
        modifier = Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.SpaceBetween
    ) {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
            TextButton(onClick = onFinished) { Text("Skip", color = Color.Gray) }
        }
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text("🕶️ PROJECT BLACKOUT", color = Color(0xFF00D4FF), fontSize = 16.sp, fontWeight = FontWeight.Bold)
            Spacer(modifier = Modifier.height(24.dp))
            Text(titles[step], color = Color.White, fontSize = 22.sp, fontWeight = FontWeight.Bold)
            Spacer(modifier = Modifier.height(12.dp))
            Text(subtitles[step], color = Color(0xFF94A3B8), fontSize = 14.sp)
        }
        Button(
            onClick = { if (step < 2) step++ else onFinished() },
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF00D4FF))
        ) {
            Text(if (step < 2) "Next →" else "Get Started 🚀", color = Color.Black, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
fun MainAppLayout() {
    var selectedTab by remember { mutableStateOf(0) }
    val tabs = listOf("🚀 Dispatch", "📷 Pair PC", "📊 Transfers", "⚙️ Settings")
    Column(modifier = Modifier.fillMaxSize()) {
        TabRow(selectedTabIndex = selectedTab, containerColor = Color(0xFF1E293B), contentColor = Color.White) {
            tabs.forEachIndexed { index, title ->
                Tab(selected = selectedTab == index, onClick = { selectedTab = index },
                    text = { Text(title, fontSize = 12.sp, fontWeight = FontWeight.Bold) })
            }
        }
        when (selectedTab) {
            0 -> DispatchScreen(onQueued = { selectedTab = 2 })
            1 -> PairScreen()
            2 -> TransferStatusScreen()
            3 -> SettingsScreen()
        }
    }
}

@Composable
fun DispatchScreen(onQueued: () -> Unit) {
    val context = LocalContext.current
    var title by remember { mutableStateOf("") }
    var description by remember { mutableStateOf("") }
    var tags by remember { mutableStateOf("") }
    var targetYoutube by remember { mutableStateOf(true) }
    var targetInstagram by remember { mutableStateOf(true) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        if (uris.isNullOrEmpty()) return@rememberLauncherForActivityResult
        val platforms = buildList {
            if (targetYoutube) add("youtube")
            if (targetInstagram) add("instagram")
        }.joinToString(",")
        val deviceId = TransferQueueManager.deviceId(context)
        val records = uris.mapIndexed { i, uri ->
            try {
                context.contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)
            } catch (_: Exception) {}
            val name = displayName(context, uri) ?: "video_${System.currentTimeMillis()}_$i.mp4"
            TransferRecord(
                transferId = "$deviceId-${System.currentTimeMillis()}-$i",
                title = if (title.isNotBlank()) (if (uris.size > 1) "$title (${i + 1})" else title) else name,
                description = description,
                tags = tags,
                platformTargets = platforms,
                videoUri = uri.toString(),
                fileName = name
            )
        }
        TransferQueueManager.enqueue(context, records)
        val svc = Intent(context, SeedingForegroundService::class.java).apply {
            action = "START_SEEDING"; putExtra("title", if (title.isBlank()) "Video transfer" else title)
        }
        ContextCompat.startForegroundService(context, svc)
        Toast.makeText(context, "${records.size} video(s) queued", Toast.LENGTH_SHORT).show()
        onQueued()
    }

    Column(
        modifier = Modifier.fillMaxSize().padding(16.dp).verticalScroll(rememberScrollState())
    ) {
        Text("Media Dispatcher", fontSize = 20.sp, fontWeight = FontWeight.Bold, color = Color.White)
        Text("Queue one or more videos to send to your PC in chunks", fontSize = 12.sp, color = Color.Gray)
        Spacer(modifier = Modifier.height(16.dp))

        val fieldColors = OutlinedTextFieldDefaults.colors(
            focusedBorderColor = Color(0xFF00D4FF), unfocusedBorderColor = Color.Gray,
            focusedTextColor = Color.White, unfocusedTextColor = Color.White
        )
        OutlinedTextField(value = title, onValueChange = { title = it }, label = { Text("Video Title") },
            modifier = Modifier.fillMaxWidth(), colors = fieldColors)
        Spacer(modifier = Modifier.height(8.dp))
        OutlinedTextField(value = description, onValueChange = { description = it }, label = { Text("Description") },
            modifier = Modifier.fillMaxWidth(), colors = fieldColors)
        Spacer(modifier = Modifier.height(8.dp))
        OutlinedTextField(value = tags, onValueChange = { tags = it }, label = { Text("Tags (comma separated)") },
            modifier = Modifier.fillMaxWidth(), colors = fieldColors)
        Spacer(modifier = Modifier.height(16.dp))

        Text("Target Publishing Platforms:", fontSize = 14.sp, color = Color.White, fontWeight = FontWeight.Bold)
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = targetYoutube, onCheckedChange = { targetYoutube = it })
            Text("YouTube", color = Color.White)
            Spacer(modifier = Modifier.width(16.dp))
            Checkbox(checked = targetInstagram, onCheckedChange = { targetInstagram = it })
            Text("Instagram", color = Color.White)
        }
        Spacer(modifier = Modifier.height(16.dp))

        Button(
            onClick = { picker.launch(arrayOf("video/*")) },
            modifier = Modifier.fillMaxWidth(),
            colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF22C55E))
        ) {
            Text("🎬 Select Videos & Queue Transfer", color = Color.White, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
fun PairScreen() {
    val context = LocalContext.current
    var status by remember { mutableStateOf("Not paired") }
    var paired by remember { mutableStateOf(PairingClient(context).isPaired()) }
    var hasCamera by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED
        )
    }
    var manualPayload by remember { mutableStateOf("") }
    val permLauncher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        hasCamera = granted
    }
    LaunchedEffect(Unit) { if (!hasCamera && !paired) permLauncher.launch(Manifest.permission.CAMERA) }

    fun tryPair(payload: String) {
        status = "Pairing…"
        attemptPair(context, payload) { ok, msg ->
            status = msg
            if (ok) paired = true
        }
    }

    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Text("Pair with your PC", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = Color.White)
        Text("Open BLACKOUT on your PC and scan the QR shown in Setup.", fontSize = 12.sp, color = Color.Gray)
        Spacer(modifier = Modifier.height(12.dp))

        if (paired) {
            Text("✅ Paired with ${PairingClient(context).getPairedIp()}", color = Color(0xFF22C55E))
        } else {
            if (hasCamera) {
                Box(modifier = Modifier.fillMaxWidth().height(300.dp)) {
                    QrScanner(onScanned = { tryPair(it) })
                }
            } else {
                Text("Camera permission not granted — paste the QR payload instead:", color = Color(0xFF94A3B8))
            }
            Spacer(modifier = Modifier.height(12.dp))
            OutlinedTextField(
                value = manualPayload, onValueChange = { manualPayload = it },
                label = { Text("Paste QR JSON payload") }, modifier = Modifier.fillMaxWidth(),
                colors = OutlinedTextFieldDefaults.colors(
                    focusedBorderColor = Color(0xFF00D4FF), unfocusedBorderColor = Color.Gray,
                    focusedTextColor = Color.White, unfocusedTextColor = Color.White
                )
            )
            Spacer(modifier = Modifier.height(8.dp))
            Button(
                onClick = { if (manualPayload.isNotBlank()) tryPair(manualPayload) },
                modifier = Modifier.fillMaxWidth(),
                colors = ButtonDefaults.buttonColors(containerColor = Color(0xFF00D4FF))
            ) { Text("Pair", color = Color.Black, fontWeight = FontWeight.Bold) }
        }
        Spacer(modifier = Modifier.height(12.dp))
        Text("Status: $status", color = Color(0xFF94A3B8), fontSize = 12.sp)
    }
}

@Composable
fun TransferStatusScreen() {
    val context = LocalContext.current
    val queue by TransferQueueManager.observeQueue(context).collectAsState(initial = emptyList())

    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Text("📊 Transfer Queue", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = Color.White)
        Spacer(modifier = Modifier.height(12.dp))
        if (queue.isEmpty()) {
            Text("No transfers yet. Queue videos from the Dispatch tab.", color = Color.Gray, fontSize = 13.sp)
        } else {
            LazyColumn(verticalArrangement = Arrangement.spacedBy(10.dp)) {
                items(queue) { rec ->
                    Card(
                        colors = CardDefaults.cardColors(containerColor = Color(0xFF1E293B)),
                        modifier = Modifier.fillMaxWidth()
                    ) {
                        Column(modifier = Modifier.padding(14.dp)) {
                            Text(rec.title.ifBlank { rec.fileName }, fontWeight = FontWeight.Bold, color = Color.White)
                            Text(statusLabel(rec.status), color = statusColor(rec.status), fontSize = 12.sp)
                            if (rec.status == "SENDING") {
                                Spacer(modifier = Modifier.height(8.dp))
                                LinearProgressIndicator(
                                    progress = rec.progress.coerceIn(0f, 1f),
                                    modifier = Modifier.fillMaxWidth(), color = Color(0xFF00D4FF)
                                )
                                Text("${(rec.progress * 100).toInt()}%", color = Color.Gray, fontSize = 11.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

@Composable
fun SettingsScreen() {
    val context = LocalContext.current
    val pc = remember { PairingClient(context) }
    Column(modifier = Modifier.fillMaxSize().padding(16.dp)) {
        Text("⚙️ Desktop Connection", fontSize = 18.sp, fontWeight = FontWeight.Bold, color = Color.White)
        Spacer(modifier = Modifier.height(16.dp))
        if (pc.isPaired()) {
            Text("Paired Desktop: ${pc.getPairedIp()}:${pc.getPairedPort()}", color = Color.White)
            Text("Status: ✅ Paired", color = Color(0xFF22C55E))
        } else {
            Text("Status: ⚠️ Not paired", color = Color(0xFFEAB308))
        }
        Spacer(modifier = Modifier.height(32.dp))
        Text("PROJECT BLACKOUT v1.0.0", color = Color(0xFF00D4FF), fontSize = 14.sp, fontWeight = FontWeight.Bold)
        Text("By VYOMA GROUP — Open Source", color = Color.Gray, fontSize = 12.sp)
    }
}

// ------------------------------------------------------------------- helpers

private fun attemptPair(context: Context, payload: String, onResult: (Boolean, String) -> Unit) {
    thread {
        try {
            val pc = PairingClient(context)
            val json = pc.parseQrCodePayload(payload)
            if (json == null) { onResult(false, "Invalid QR payload"); return@thread }
            val ip = json.optString("ip")
            val port = json.optInt("port", 51413)
            val secret = json.optString("secret")
            val pin = json.optString("pin")
            if (ip.isBlank() || secret.isBlank()) { onResult(false, "Payload missing ip/secret"); return@thread }
            val deviceId = TransferQueueManager.deviceId(context)
            val result = pc.executeHandshake(ip, port, secret, pin, deviceId, Build.MODEL ?: "Android")
            onResult(result.first, result.second)
        } catch (e: Exception) {
            onResult(false, e.localizedMessage ?: "Pairing failed")
        }
    }
}

private fun displayName(context: Context, uri: Uri): String? {
    return try {
        context.contentResolver.query(uri, null, null, null, null)?.use { c ->
            if (c.moveToFirst()) {
                val idx = c.getColumnIndex(OpenableColumns.DISPLAY_NAME)
                if (idx != -1) c.getString(idx) else null
            } else null
        }
    } catch (e: Exception) {
        null
    }
}

private fun statusLabel(status: String): String = when (status) {
    "QUEUED" -> "Queued"
    "WAITING_FOR_NETWORK" -> "Waiting for internet…"
    "SENDING" -> "Sending in chunks…"
    "COMPLETED" -> "✅ Delivered to PC"
    "FAILED" -> "❌ Failed"
    else -> status
}

private fun statusColor(status: String): Color = when (status) {
    "WAITING_FOR_NETWORK" -> Color(0xFFEAB308)
    "SENDING" -> Color(0xFF00D4FF)
    "COMPLETED" -> Color(0xFF22C55E)
    "FAILED" -> Color(0xFFEF4444)
    else -> Color(0xFF94A3B8)
}

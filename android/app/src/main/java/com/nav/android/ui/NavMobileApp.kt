package com.nav.android.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nav.android.data.MessageItem

private val BgDark = Color(0xFF0F172A)
private val CardDark = Color(0xFF1E293B)
private val Indigo = Color(0xFF4F46E5)
private val TextMain = Color(0xFFF1F5F9)
private val TextDim = Color(0xFF94A3B8)
private val GreenOk = Color(0xFF34D399)
private val AmberWarn = Color(0xFFFBBF24)
private val RoseErr = Color(0xFFF87171)

@Composable
fun NavMobileApp(vm: NavViewModel) {
    var tab by remember { mutableStateOf("chat") }

    MaterialTheme(colorScheme = darkColorScheme(background = BgDark, surface = CardDark, primary = Indigo)) {
        Column(modifier = Modifier.fillMaxSize().background(BgDark)) {
            TopBar(vm, tab) { tab = it }
            Banners(vm)
            Box(modifier = Modifier.weight(1f).fillMaxWidth()) {
                when (tab) {
                    "chat" -> ChatTab(vm)
                    "sessions" -> SessionsTab(vm) { tab = "chat" }
                    "pairing" -> PairingTab(vm)
                }
            }
        }
    }
}

@Composable
private fun TopBar(vm: NavViewModel, currentTab: String, onSelectTab: (String) -> Unit) {
    val status = vm.nodeStatus
    Column(modifier = Modifier.fillMaxWidth().background(CardDark).padding(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            Text("NAV Mobile", color = TextMain, fontWeight = FontWeight.Bold, fontSize = 16.sp)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                StatusPill(
                    text = if (status.paired) status.deviceName else "Unpaired",
                    color = if (status.paired) GreenOk else AmberWarn
                )
                StatusPill(
                    text = if (vm.isCoreReachable) "Online" else "Offline",
                    color = if (vm.isCoreReachable) GreenOk else RoseErr
                )
                if (vm.pendingCount > 0) {
                    StatusPill(text = "${vm.pendingCount} pending", color = AmberWarn)
                }
            }
        }
        Spacer(Modifier.height(8.dp))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            TabBtn("Chat", currentTab == "chat") { onSelectTab("chat") }
            TabBtn("Sessions (${vm.sessions.size})", currentTab == "sessions") { onSelectTab("sessions") }
            TabBtn("Pairing & Node", currentTab == "pairing") { onSelectTab("pairing") }
        }
    }
}

@Composable
private fun StatusPill(text: String, color: Color) {
    Surface(color = color.copy(alpha = 0.18f), shape = RoundedCornerShape(12.dp)) {
        Text(
            text = text,
            color = color,
            fontSize = 11.sp,
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp)
        )
    }
}

@Composable
private fun TabBtn(label: String, active: Boolean, onClick: () -> Unit) {
    Button(
        onClick = onClick,
        colors = ButtonDefaults.buttonColors(containerColor = if (active) Indigo else BgDark),
        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp),
        modifier = Modifier.height(32.dp)
    ) {
        Text(label, fontSize = 12.sp, color = TextMain)
    }
}

@Composable
private fun Banners(vm: NavViewModel) {
    vm.errorMessage?.let { msg ->
        Surface(
            color = RoseErr.copy(alpha = 0.2f),
            modifier = Modifier.fillMaxWidth().clickable { vm.dismissMessages() }
        ) {
            Text(msg, color = RoseErr, fontSize = 12.sp, modifier = Modifier.padding(10.dp))
        }
    }
    vm.syncMessage?.let { msg ->
        Surface(
            color = Indigo.copy(alpha = 0.25f),
            modifier = Modifier.fillMaxWidth().clickable { vm.dismissMessages() }
        ) {
            Text(msg, color = TextMain, fontSize = 12.sp, modifier = Modifier.padding(10.dp))
        }
    }
}

@Composable
private fun ChatTab(vm: NavViewModel) {
    var input by remember { mutableStateOf("") }
    val allMessages = vm.messages + vm.pendingMessages

    Column(modifier = Modifier.fillMaxSize().padding(12.dp)) {
        if (vm.activeSessionId == null) {
            Box(modifier = Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.Center) {
                Column(horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("No active session.", color = TextDim, fontSize = 14.sp)
                    Spacer(Modifier.height(8.dp))
                    Button(onClick = { vm.createNewSession() }) { Text("Start New Conversation") }
                }
            }
        } else {
            LazyColumn(
                modifier = Modifier.weight(1f).fillMaxWidth(),
                verticalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                items(allMessages, key = { it.messageId }) { m -> MessageBubble(m) }
                vm.streamingText?.let { partial ->
                    item(key = "streaming_preview") {
                        MessageBubble(
                            MessageItem(
                                messageId = "stream",
                                sessionId = vm.activeSessionId ?: "",
                                role = "assistant",
                                content = "$partial ▍",
                                createdAt = "streaming..."
                            )
                        )
                    }
                }
            }
        }

        Row(
            modifier = Modifier.fillMaxWidth().padding(top = 8.dp),
            verticalAlignment = Alignment.CenterVertically
        ) {
            OutlinedTextField(
                value = input,
                onValueChange = { input = it },
                placeholder = { Text("Message NAV...", color = TextDim, fontSize = 13.sp) },
                modifier = Modifier.weight(1f),
                singleLine = false,
                maxLines = 3
            )
            Spacer(Modifier.width(8.dp))
            Button(
                onClick = {
                    val trimmed = input.trim()
                    if (trimmed.isNotEmpty()) {
                        vm.sendMessage(trimmed)
                        input = ""
                    }
                },
                enabled = !vm.isStreaming && input.isNotBlank() && vm.activeSessionId != null
            ) {
                Text(if (vm.isStreaming) "..." else "Send")
            }
        }
    }
}

@Composable
private fun MessageBubble(m: MessageItem) {
    val isUser = m.role == "user"
    val bg = when {
        m.isPendingSync -> AmberWarn.copy(alpha = 0.22f)
        isUser -> Indigo
        else -> CardDark
    }
    Column(
        modifier = Modifier.fillMaxWidth(),
        horizontalAlignment = if (isUser) Alignment.End else Alignment.Start
    ) {
        Surface(color = bg, shape = RoundedCornerShape(12.dp)) {
            Column(modifier = Modifier.padding(10.dp).widthIn(max = 300.dp)) {
                Text(m.content, color = TextMain, fontSize = 13.sp)
                if (m.isPendingSync) {
                    Text(
                        "Pending sync — not yet accepted by Core",
                        color = AmberWarn,
                        fontSize = 10.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }
        }
    }
}

@Composable
private fun SessionsTab(vm: NavViewModel, onPicked: () -> Unit) {
    Column(modifier = Modifier.fillMaxSize().padding(12.dp)) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Button(onClick = { vm.createNewSession(); onPicked() }) { Text("+ New Session") }
            OutlinedButton(onClick = { vm.loadSessions() }) { Text("Refresh") }
        }
        Spacer(Modifier.height(10.dp))
        LazyColumn(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            items(vm.sessions, key = { it.sessionId }) { s ->
                val active = s.sessionId == vm.activeSessionId
                Surface(
                    color = if (active) Indigo.copy(alpha = 0.3f) else CardDark,
                    shape = RoundedCornerShape(10.dp),
                    modifier = Modifier.fillMaxWidth().clickable {
                        vm.selectSession(s.sessionId)
                        onPicked()
                    }
                ) {
                    Column(modifier = Modifier.padding(12.dp)) {
                        Text(s.title, color = TextMain, fontWeight = FontWeight.Medium, fontSize = 14.sp)
                        Text(
                            "${s.turnsCount} turns • ${s.status} • ${s.sessionId}",
                            color = TextDim,
                            fontSize = 11.sp
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun PairingTab(vm: NavViewModel) {
    val status = vm.nodeStatus
    var code by remember { mutableStateOf("") }
    var name by remember { mutableStateOf(status.deviceName) }
    var endpoint by remember { mutableStateOf(status.coreEndpoint) }

    LazyColumn(
        modifier = Modifier.fillMaxSize().padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        item {
            Surface(color = CardDark, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text("Device Identity", color = TextMain, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    Text("Paired: ${status.paired}", color = TextDim, fontSize = 12.sp)
                    Text("Device ID: ${status.deviceId ?: "unassigned"}", color = TextDim, fontSize = 12.sp, fontFamily = FontFamily.Monospace)
                    Text("Mode: ${status.executionMode}", color = TextDim, fontSize = 12.sp)
                    Text("Pending outbox: ${vm.pendingCount}", color = TextDim, fontSize = 12.sp)
                }
            }
        }
        item {
            Surface(color = CardDark, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Claim Pairing Challenge", color = TextMain, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    OutlinedTextField(
                        value = code,
                        onValueChange = { code = it.uppercase() },
                        label = { Text("8-char Challenge Code") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    OutlinedTextField(
                        value = name,
                        onValueChange = { name = it },
                        label = { Text("Device Name") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Button(
                        onClick = { vm.claimPairing(code, name); code = "" },
                        enabled = code.length >= 4 && !vm.isLoading,
                        modifier = Modifier.fillMaxWidth()
                    ) { Text("Claim & Pair Android Node") }
                }
            }
        }
        item {
            Surface(color = CardDark, shape = RoundedCornerShape(12.dp), modifier = Modifier.fillMaxWidth()) {
                Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Private Core Endpoint & Sync", color = TextMain, fontWeight = FontWeight.Bold, fontSize = 14.sp)
                    OutlinedTextField(
                        value = endpoint,
                        onValueChange = { endpoint = it },
                        label = { Text("Core URL (emulator: http://10.0.2.2:8000)") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth()
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(onClick = { vm.saveEndpoint(endpoint) }) { Text("Save URL") }
                        Button(onClick = { vm.reconcileNow() }) { Text("Sync Now") }
                        if (status.paired) {
                            OutlinedButton(onClick = { vm.unpair() }) { Text("Unpair") }
                        }
                    }
                    Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        listOf("ADAPTIVE", "LOCAL_ONLY", "PRIVATE_CORE").forEach { mode ->
                            OutlinedButton(onClick = { vm.saveExecutionMode(mode) }) {
                                Text(mode, fontSize = 10.sp)
                            }
                        }
                    }
                }
            }
        }
    }
}

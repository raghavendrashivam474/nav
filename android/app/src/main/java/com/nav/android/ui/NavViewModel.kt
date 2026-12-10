package com.nav.android.ui

import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import com.nav.android.data.CredentialStore
import com.nav.android.data.LocalOutboxStore
import com.nav.android.data.MessageItem
import com.nav.android.data.NavApiClient
import com.nav.android.data.NodeStatus
import com.nav.android.data.OutboxOp
import com.nav.android.data.SessionHeader
import com.nav.android.sync.SyncManager
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant
import java.util.UUID

class NavViewModel(
    private val credentials: CredentialStore,
    private val apiClient: NavApiClient,
    private val outboxStore: LocalOutboxStore,
    private val syncManager: SyncManager
) {
    var nodeStatus by mutableStateOf(credentials.getNodeStatus())
        private set
    var isCoreReachable by mutableStateOf(false)
        private set
    var sessions by mutableStateOf(listOf<SessionHeader>())
        private set
    var activeSessionId by mutableStateOf<String?>(null)
        private set
    var messages by mutableStateOf(listOf<MessageItem>())
        private set
    var pendingMessages by mutableStateOf(listOf<MessageItem>())
        private set
    var streamingText by mutableStateOf<String?>(null)
        private set
    var isStreaming by mutableStateOf(false)
        private set
    var isLoading by mutableStateOf(false)
        private set
    var syncMessage by mutableStateOf<String?>(null)
        private set
    var errorMessage by mutableStateOf<String?>(null)
        private set
    var pendingCount by mutableStateOf(0)
        private set

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    fun refreshStatus() {
        nodeStatus = credentials.getNodeStatus()
        pendingCount = outboxStore.size()
    }

    fun refreshAll() {
        refreshStatus()
        checkHealth()
        if (credentials.isPaired) {
            loadSessions()
        } else {
            sessions = outboxStore.getSessions()
        }
    }

    fun onForeground() {
        checkHealth()
        if (credentials.isPaired) {
            reconcileNow()
        }
    }

    fun checkHealth() {
        scope.launch {
            isCoreReachable = try {
                withContext(Dispatchers.IO) { apiClient.checkHealth() }
            } catch (_: Exception) {
                false
            }
        }
    }

    fun loadSessions() {
        scope.launch {
            isLoading = true
            errorMessage = null
            try {
                val list = withContext(Dispatchers.IO) { apiClient.listSessions() }
                outboxStore.setSessions(list)
                sessions = list
                if (activeSessionId == null && list.isNotEmpty()) {
                    selectSession(list[0].sessionId)
                }
            } catch (e: Exception) {
                if (e.message == "AUTH_REVOKED") {
                    errorMessage = "Device authorization revoked. Please re-pair."
                } else {
                    errorMessage = "Could not load sessions: ${e.message}"
                    sessions = outboxStore.getSessions()
                }
            } finally {
                isLoading = false
                refreshStatus()
            }
        }
    }

    fun selectSession(sessionId: String) {
        activeSessionId = sessionId
        pendingMessages = emptyList()
        scope.launch {
            try {
                val msgs = withContext(Dispatchers.IO) { apiClient.listMessages(sessionId) }
                outboxStore.setMessages(sessionId, msgs)
                messages = msgs
            } catch (e: Exception) {
                if (e.message == "AUTH_REVOKED") {
                    errorMessage = "Device authorization revoked. Please re-pair."
                } else {
                    messages = outboxStore.getMessages(sessionId)
                    errorMessage = "Offline: showing cached messages."
                }
            }
        }
    }

    fun createNewSession() {
        scope.launch {
            isLoading = true
            try {
                val created = withContext(Dispatchers.IO) { apiClient.createSession() }
                sessions = listOf(created) + sessions
                selectSession(created.sessionId)
            } catch (e: Exception) {
                errorMessage = "Could not create session: ${e.message}"
            } finally {
                isLoading = false
            }
        }
    }

    fun sendMessage(text: String) {
        val sid = activeSessionId ?: return
        if (isStreaming || text.isBlank()) return
        isStreaming = true
        streamingText = ""
        errorMessage = null

        val userBubble = MessageItem(
            messageId = "temp_usr_${System.currentTimeMillis()}",
            sessionId = sid,
            role = "user",
            content = text,
            createdAt = Instant.now().toString()
        )
        messages = messages + userBubble

        scope.launch(Dispatchers.IO) {
            val accumulated = StringBuilder()
            try {
                apiClient.sendMessageStream(
                    sessionId = sid,
                    text = text,
                    onToken = { token ->
                        accumulated.append(token)
                        scope.launch(Dispatchers.Main) {
                            streamingText = accumulated.toString()
                        }
                    },
                    onDone = { finalContent ->
                        scope.launch(Dispatchers.Main) {
                            val assistant = MessageItem(
                                messageId = "msg_${System.currentTimeMillis()}",
                                sessionId = sid,
                                role = "assistant",
                                content = finalContent,
                                createdAt = Instant.now().toString()
                            )
                            messages = messages + assistant
                            streamingText = null
                            isStreaming = false
                            loadSessions()
                        }
                    },
                    onError = { err ->
                        scope.launch(Dispatchers.Main) {
                            if (!isCoreReachable) {
                                queueOfflineTurn(sid, text)
                            } else {
                                errorMessage = err
                            }
                            streamingText = null
                            isStreaming = false
                        }
                    }
                )
            } catch (e: Exception) {
                withContext(Dispatchers.Main) {
                    queueOfflineTurn(sid, text)
                    streamingText = null
                    isStreaming = false
                }
            }
        }
    }

    private fun queueOfflineTurn(sessionId: String, text: String) {
        val turnId = "turn_${UUID.randomUUID().toString().replace("-", "").take(12)}"
        val now = Instant.now().toString()
        val pending = MessageItem(
            messageId = turnId,
            sessionId = sessionId,
            role = "user",
            content = text,
            createdAt = now,
            isPendingSync = true
        )
        pendingMessages = pendingMessages + pending
        val payload = "{\"session_id\":\"$sessionId\",\"role\":\"user\",\"content\":${jsonEscape(text)},\"created_at\":\"$now\",\"status\":\"completed\"}"
        outboxStore.enqueue(
            OutboxOp(
                operationId = UUID.randomUUID().toString(),
                deviceId = credentials.deviceId ?: "unknown",
                entityType = "turn",
                entityId = turnId,
                operationType = "append_turn",
                payloadJson = payload,
                createdAt = now
            )
        )
        refreshStatus()
        syncMessage = "Offline: turn queued for sync (not yet accepted by Core)."
    }

    private fun jsonEscape(raw: String): String {
        return "\"" + raw.replace("\\", "\\\\").replace("\"", "\\\"").replace("\n", "\\n") + "\""
    }

    fun claimPairing(code: String, name: String) {
        scope.launch {
            isLoading = true
            errorMessage = null
            syncMessage = null
            try {
                withContext(Dispatchers.IO) { apiClient.claimPairing(code, name) }
                syncMessage = "Paired successfully."
                refreshStatus()
                loadSessions()
            } catch (e: Exception) {
                errorMessage = e.message ?: "Pairing failed."
            } finally {
                isLoading = false
            }
        }
    }

    fun reconcileNow() {
        scope.launch {
            errorMessage = null
            try {
                val result = withContext(Dispatchers.IO) { syncManager.reconcile() }
                if (result.error == null) {
                    syncMessage = "Synced at ${result.serverTimestamp}. Deltas: ${result.inboundDeltaCount}."
                    pendingMessages = emptyList()
                    loadSessions()
                    activeSessionId?.let { selectSession(it) }
                } else if (result.error == "AUTH_REVOKED") {
                    errorMessage = "Device revoked. Please re-pair."
                } else if (result.error != "IN_PROGRESS") {
                    syncMessage = "Sync note: ${result.error}"
                }
            } catch (e: Exception) {
                syncMessage = "Sync failed: ${e.message}"
            } finally {
                refreshStatus()
            }
        }
    }

    fun saveEndpoint(endpoint: String) {
        credentials.coreEndpoint = endpoint
        refreshStatus()
        checkHealth()
    }

    fun saveExecutionMode(mode: String) {
        credentials.executionMode = mode
        refreshStatus()
    }

    fun unpair() {
        credentials.clearCredentials()
        sessions = emptyList()
        messages = emptyList()
        pendingMessages = emptyList()
        activeSessionId = null
        refreshStatus()
    }

    fun dismissMessages() {
        errorMessage = null
        syncMessage = null
    }
}

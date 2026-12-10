package com.nav.android.data

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL

class NavApiClient(private val credentials: CredentialStore) {

    private fun openConnection(path: String, method: String = "GET", auth: Boolean = true): HttpURLConnection {
        val base = credentials.coreEndpoint
        val url = URL("$base$path")
        val conn = url.openConnection() as HttpURLConnection
        conn.requestMethod = method
        conn.connectTimeout = 8000
        conn.readTimeout = 15000
        conn.setRequestProperty("Accept", "application/json")
        if (auth) {
            val token = credentials.deviceToken ?: "nav-dev-secret-token"
            conn.setRequestProperty("Authorization", "Bearer $token")
        }
        return conn
    }

    suspend fun checkHealth(): Boolean = withContext(Dispatchers.IO) {
        try {
            val conn = openConnection("/health", auth = false)
            conn.responseCode == 200
        } catch (_: Exception) {
            false
        }
    }

    suspend fun claimPairing(challengeCode: String, deviceName: String): ClaimPairingResponse = withContext(Dispatchers.IO) {
        val conn = openConnection("/api/v1/devices/pairing/claim", method = "POST", auth = false)
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "application/json")

        val body = JSONObject().apply {
            put("challenge_code", challengeCode.trim().uppercase())
            put("device_name", deviceName.trim())
            put("device_type", "android")
            put("metadata", JSONObject().apply { put("client", "nav-android") })
        }

        OutputStreamWriter(conn.outputStream).use { it.write(body.toString()) }

        val code = conn.responseCode
        if (code != 201 && code != 200) {
            val errText = conn.errorStream?.bufferedReader()?.use { it.readText() } ?: "HTTP $code"
            throw Exception("Pairing failed ($code): $errText")
        }

        val respText = conn.inputStream.bufferedReader().use { it.readText() }
        val json = JSONObject(respText)

        val result = ClaimPairingResponse(
            deviceId = json.getString("device_id"),
            userId = json.getString("user_id"),
            deviceName = json.getString("device_name"),
            deviceType = json.getString("device_type"),
            status = json.getString("status"),
            token = json.getString("token"),
            createdAt = json.getString("created_at")
        )

        credentials.deviceId = result.deviceId
        credentials.deviceToken = result.token
        credentials.deviceName = result.deviceName
        result
    }

    suspend fun listSessions(): List<SessionHeader> = withContext(Dispatchers.IO) {
        val conn = openConnection("/api/v1/sessions")
        val code = conn.responseCode
        if (code == 401 || code == 403) {
            credentials.clearCredentials()
            throw Exception("AUTH_REVOKED")
        }
        if (code != 200) throw Exception("Failed to list sessions: HTTP $code")

        val raw = conn.inputStream.bufferedReader().use { it.readText() }
        val arr = JSONObject(raw).getJSONArray("sessions")
        val result = mutableListOf<SessionHeader>()
        for (i in 0 until arr.length()) {
            val obj = arr.getJSONObject(i)
            result.add(
                SessionHeader(
                    sessionId = obj.getString("session_id"),
                    userId = obj.getString("user_id"),
                    title = obj.getString("title"),
                    status = obj.getString("status"),
                    createdAt = obj.getString("created_at"),
                    lastActivityAt = obj.getString("last_activity_at"),
                    turnsCount = obj.optInt("turns_count", 0)
                )
            )
        }
        result
    }

    suspend fun createSession(title: String = "New Mobile Chat"): SessionHeader = withContext(Dispatchers.IO) {
        val conn = openConnection("/api/v1/sessions", method = "POST")
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "application/json")
        val body = JSONObject().apply { put("title", title) }
        OutputStreamWriter(conn.outputStream).use { it.write(body.toString()) }

        val code = conn.responseCode
        if (code != 201 && code != 200) throw Exception("Failed to create session: HTTP $code")

        val obj = JSONObject(conn.inputStream.bufferedReader().use { it.readText() })
        SessionHeader(
            sessionId = obj.getString("session_id"),
            userId = obj.getString("user_id"),
            title = obj.getString("title"),
            status = obj.getString("status"),
            createdAt = obj.getString("created_at"),
            lastActivityAt = obj.getString("last_activity_at"),
            turnsCount = obj.optInt("turns_count", 0)
        )
    }

    suspend fun listMessages(sessionId: String): List<MessageItem> = withContext(Dispatchers.IO) {
        val conn = openConnection("/api/v1/sessions/$sessionId/messages")
        val code = conn.responseCode
        if (code == 401 || code == 403) {
            credentials.clearCredentials()
            throw Exception("AUTH_REVOKED")
        }
        if (code != 200) throw Exception("Failed to fetch messages: HTTP $code")

        val raw = conn.inputStream.bufferedReader().use { it.readText() }
        val arr = JSONObject(raw).getJSONArray("messages")
        val result = mutableListOf<MessageItem>()
        for (i in 0 until arr.length()) {
            val obj = arr.getJSONObject(i)
            result.add(
                MessageItem(
                    messageId = obj.getString("message_id"),
                    sessionId = obj.getString("session_id"),
                    role = obj.getString("role"),
                    content = obj.getString("content"),
                    createdAt = obj.getString("created_at")
                )
            )
        }
        result
    }

    suspend fun sendMessageStream(
        sessionId: String,
        text: String,
        onToken: (String) -> Unit,
        onDone: (String) -> Unit,
        onError: (String) -> Unit
    ) = withContext(Dispatchers.IO) {
        try {
            val conn = openConnection("/api/v1/sessions/$sessionId/messages", method = "POST")
            conn.doOutput = true
            conn.setRequestProperty("Content-Type", "application/json")
            val body = JSONObject().apply {
                put("text", text)
                put("stream", true)
            }
            OutputStreamWriter(conn.outputStream).use { it.write(body.toString()) }

            val code = conn.responseCode
            if (code == 401 || code == 403) {
                credentials.clearCredentials()
                onError("Device authorization revoked or expired.")
                return@withContext
            }
            if (code != 200) {
                onError("Stream failed: HTTP $code")
                return@withContext
            }

            val reader = BufferedReader(InputStreamReader(conn.inputStream, "UTF-8"))
            var eventType = ""
            var accumulated = ""

            reader.forEachLine { line ->
                when {
                    line.startsWith("event: ") -> {
                        eventType = line.substring(7).trim()
                    }
                    line.startsWith("data: ") -> {
                        val dataStr = line.substring(6).trim()
                        if (eventType == "token" && dataStr.isNotEmpty()) {
                            try {
                                val token = JSONObject(dataStr).optString("token", "")
                                if (token.isNotEmpty()) {
                                    accumulated += token
                                    onToken(token)
                                }
                            } catch (_: Exception) {}
                        } else if (eventType == "done") {
                            try {
                                val finalContent = JSONObject(dataStr).optString("content", accumulated)
                                onDone(finalContent)
                            } catch (_: Exception) {
                                onDone(accumulated)
                            }
                        } else if (eventType == "error") {
                            onError(dataStr)
                        }
                    }
                }
            }
        } catch (e: Exception) {
            onError(e.message ?: "Streaming network error")
        }
    }

    suspend fun reconcileSync(deviceId: String, ops: List<OutboxOp>, lastSyncTimestamp: String? = null): SyncResult = withContext(Dispatchers.IO) {
        val conn = openConnection("/api/v1/sync/batch", method = "POST")
        conn.doOutput = true
        conn.setRequestProperty("Content-Type", "application/json")

        val opsArray = JSONArray()
        ops.forEach { opsArray.put(it.toJson()) }

        val body = JSONObject().apply {
            put("device_id", deviceId)
            put("operations", opsArray)
            if (lastSyncTimestamp != null) put("last_sync_timestamp", lastSyncTimestamp)
        }

        OutputStreamWriter(conn.outputStream).use { it.write(body.toString()) }

        val code = conn.responseCode
        if (code == 401 || code == 403) {
            credentials.clearCredentials()
            return@withContext SyncResult("", emptyList(), 0, "AUTH_REVOKED")
        }
        if (code != 200) {
            return@withContext SyncResult("", emptyList(), 0, "HTTP $code")
        }

        val raw = conn.inputStream.bufferedReader().use { it.readText() }
        val json = JSONObject(raw)
        val ackArr = json.getJSONArray("acknowledged_ids")
        val acks = mutableListOf<String>()
        for (i in 0 until ackArr.length()) {
            acks.add(ackArr.getString(i))
        }
        val deltas = json.optJSONArray("inbound_deltas")?.length() ?: 0

        SyncResult(
            serverTimestamp = json.getString("server_timestamp"),
            acknowledgedIds = acks,
            inboundDeltaCount = deltas
        )
    }
}

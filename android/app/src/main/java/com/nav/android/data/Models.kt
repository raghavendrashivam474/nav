package com.nav.android.data

import org.json.JSONArray
import org.json.JSONObject

data class NodeStatus(
    val paired: Boolean,
    val deviceId: String?,
    val deviceName: String,
    val coreEndpoint: String,
    val executionMode: String,
    val appVersion: String = "0.1.0"
)

data class ClaimPairingResponse(
    val deviceId: String,
    val userId: String,
    val deviceName: String,
    val deviceType: String,
    val status: String,
    val token: String,
    val createdAt: String
)

data class SessionHeader(
    val sessionId: String,
    val userId: String,
    val title: String,
    val status: String,
    val createdAt: String,
    val lastActivityAt: String,
    val turnsCount: Int
)

data class MessageItem(
    val messageId: String,
    val sessionId: String,
    val role: String,
    val content: String,
    val createdAt: String,
    val isPendingSync: Boolean = false
)

data class OutboxOp(
    val operationId: String,
    val deviceId: String,
    val entityType: String,
    val entityId: String,
    val operationType: String,
    val payloadJson: String,
    val createdAt: String,
    val baseRevision: Int = 1
) {
    fun toJson(): JSONObject {
        return JSONObject().apply {
            put("operation_id", operationId)
            put("device_id", deviceId)
            put("entity_type", entityType)
            put("entity_id", entityId)
            put("operation_type", operationType)
            put("payload", JSONObject(payloadJson))
            put("created_at", createdAt)
            put("base_revision", baseRevision)
        }
    }
}

data class SyncResult(
    val serverTimestamp: String,
    val acknowledgedIds: List<String>,
    val inboundDeltaCount: Int,
    val error: String? = null
)

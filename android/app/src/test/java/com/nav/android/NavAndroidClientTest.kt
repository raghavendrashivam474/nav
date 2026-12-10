package com.nav.android

import com.nav.android.data.CredentialStore
import com.nav.android.data.LocalOutboxStore
import com.nav.android.data.MessageItem
import com.nav.android.data.NavApiClient
import com.nav.android.data.OutboxOp
import com.nav.android.sync.SyncManager
import kotlinx.coroutines.test.runTest
import org.junit.Assert.*
import org.junit.Test

class NavAndroidClientTest {

    @Test
    fun credentialStore_defaultsUnpaired_andPersistsInMemory() {
        val store = CredentialStore(context = null)
        assertFalse(store.isPaired)
        assertEquals("ADAPTIVE", store.executionMode)

        store.deviceId = "dev_and_abc123"
        store.deviceToken = "nav_tok_secret"
        store.coreEndpoint = "http://192.168.1.10:8000/"
        assertTrue(store.isPaired)
        assertEquals("http://192.168.1.10:8000", store.coreEndpoint)

        store.clearCredentials()
        assertFalse(store.isPaired)
    }

    @Test
    fun localOutboxStore_enqueuesAndRemovesOnlyAcknowledgedIds() {
        val outbox = LocalOutboxStore()
        val op1 = OutboxOp(
            operationId = "op-1",
            deviceId = "dev_and_1",
            entityType = "turn",
            entityId = "turn_1",
            operationType = "append_turn",
            payloadJson = """{"session_id":"s1","role":"user","content":"hi","created_at":"2026-03-30T00:00:00Z"}""",
            createdAt = "2026-03-30T00:00:00Z"
        )
        val op2 = op1.copy(operationId = "op-2", entityId = "turn_2")
        outbox.enqueue(op1)
        outbox.enqueue(op2)
        assertEquals(2, outbox.size())

        val json = op1.toJson()
        assertEquals("op-1", json.getString("operation_id"))
        assertEquals("turn", json.getString("entity_type"))
        assertEquals("s1", json.getJSONObject("payload").getString("session_id"))

        outbox.removeAcknowledged(setOf("op-1"))
        assertEquals(1, outbox.size())
        assertEquals("op-2", outbox.peekAll().single().operationId)
    }

    @Test
    fun syncManager_rejectsWhenUnpaired() = runTest {
        val creds = CredentialStore(context = null)
        val outbox = LocalOutboxStore()
        val api = NavApiClient(creds)
        val sync = SyncManager(api, outbox, creds)

        val res = sync.reconcile()
        assertEquals("UNPAIRED", res.error)
    }

    @Test
    fun localOutboxStore_cachesMessagesWithPendingFlag() {
        val outbox = LocalOutboxStore()
        outbox.appendMessage(
            "sess_1",
            MessageItem(
                messageId = "m1",
                sessionId = "sess_1",
                role = "user",
                content = "queued offline",
                createdAt = "2026-03-30T00:00:00Z",
                isPendingSync = true
            )
        )
        val cached = outbox.getMessages("sess_1")
        assertEquals(1, cached.size)
        assertTrue(cached[0].isPendingSync)
    }
}

package com.nav.android.sync

import com.nav.android.data.CredentialStore
import com.nav.android.data.LocalOutboxStore
import com.nav.android.data.NavApiClient
import com.nav.android.data.SyncResult
import java.util.concurrent.atomic.AtomicBoolean

class SyncManager(
    private val apiClient: NavApiClient,
    private val outboxStore: LocalOutboxStore,
    private val credentials: CredentialStore
) {
    private val isSyncing = AtomicBoolean(false)
    var lastSyncTimestamp: String? = null

    suspend fun reconcile(): SyncResult {
        if (!credentials.isPaired) {
            return SyncResult("", emptyList(), 0, "UNPAIRED")
        }
        if (!isSyncing.compareAndSet(false, true)) {
            return SyncResult("", emptyList(), 0, "IN_PROGRESS")
        }

        return try {
            val deviceId = credentials.deviceId ?: return SyncResult("", emptyList(), 0, "NO_DEVICE_ID")
            val pendingOps = outboxStore.peekAll()

            val result = apiClient.reconcileSync(
                deviceId = deviceId,
                ops = pendingOps,
                lastSyncTimestamp = lastSyncTimestamp
            )

            if (result.error == null) {
                outboxStore.removeAcknowledged(result.acknowledgedIds.toSet())
                lastSyncTimestamp = result.serverTimestamp
            }
            result
        } finally {
            isSyncing.set(false)
        }
    }
}

package com.nav.android.data

import android.content.Context
import android.content.SharedPreferences

class CredentialStore(private val context: Context? = null) {
    private val memoryFallback = mutableMapOf<String, String>()

    private val prefs: SharedPreferences? by lazy {
        try {
            context?.getSharedPreferences("nav_device_prefs", Context.MODE_PRIVATE)
        } catch (_: Exception) {
            null
        }
    }

    var deviceId: String?
        get() = prefs?.getString("device_id", null) ?: memoryFallback["device_id"]
        set(value) {
            if (value != null) {
                prefs?.edit()?.putString("device_id", value)?.apply()
                memoryFallback["device_id"] = value
            } else {
                prefs?.edit()?.remove("device_id")?.apply()
                memoryFallback.remove("device_id")
            }
        }

    var deviceToken: String?
        get() = prefs?.getString("device_token", null) ?: memoryFallback["device_token"]
        set(value) {
            if (value != null) {
                prefs?.edit()?.putString("device_token", value)?.apply()
                memoryFallback["device_token"] = value
            } else {
                prefs?.edit()?.remove("device_token")?.apply()
                memoryFallback.remove("device_token")
            }
        }

    var deviceName: String
        get() = prefs?.getString("device_name", "Android Phone") ?: (memoryFallback["device_name"] ?: "Android Phone")
        set(value) {
            prefs?.edit()?.putString("device_name", value)?.apply()
            memoryFallback["device_name"] = value
        }

    var coreEndpoint: String
        get() = prefs?.getString("core_endpoint", "http://10.0.2.2:8000") ?: (memoryFallback["core_endpoint"] ?: "http://10.0.2.2:8000")
        set(value) {
            val normalized = value.trim().removeSuffix("/")
            prefs?.edit()?.putString("core_endpoint", normalized)?.apply()
            memoryFallback["core_endpoint"] = normalized
        }

    var executionMode: String
        get() = prefs?.getString("execution_mode", "ADAPTIVE") ?: (memoryFallback["execution_mode"] ?: "ADAPTIVE")
        set(value) {
            prefs?.edit()?.putString("execution_mode", value.uppercase())?.apply()
            memoryFallback["execution_mode"] = value.uppercase()
        }

    val isPaired: Boolean
        get() = !deviceId.isNullOrBlank() && !deviceToken.isNullOrBlank()

    fun getNodeStatus(): NodeStatus {
        return NodeStatus(
            paired = isPaired,
            deviceId = deviceId,
            deviceName = deviceName,
            coreEndpoint = coreEndpoint,
            executionMode = executionMode
        )
    }

    fun clearCredentials() {
        deviceId = null
        deviceToken = null
    }
}

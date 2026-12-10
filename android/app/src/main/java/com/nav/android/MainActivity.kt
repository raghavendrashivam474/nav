package com.nav.android

import android.content.Context
import android.net.ConnectivityManager
import android.net.Network
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import com.nav.android.data.CredentialStore
import com.nav.android.data.LocalOutboxStore
import com.nav.android.data.NavApiClient
import com.nav.android.sync.SyncManager
import com.nav.android.ui.NavMobileApp
import com.nav.android.ui.NavViewModel

class MainActivity : ComponentActivity() {
    private lateinit var viewModel: NavViewModel
    private var connectivityManager: ConnectivityManager? = null

    private val networkCallback = object : ConnectivityManager.NetworkCallback() {
        override fun onAvailable(network: Network) {
            runOnUiThread { viewModel.onForeground() }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val credentials = CredentialStore(applicationContext)
        val outbox = LocalOutboxStore()
        val api = NavApiClient(credentials)
        val sync = SyncManager(api, outbox, credentials)
        viewModel = NavViewModel(credentials, api, outbox, sync)

        connectivityManager = getSystemService(Context.CONNECTIVITY_SERVICE) as? ConnectivityManager
        try {
            connectivityManager?.registerDefaultNetworkCallback(networkCallback)
        } catch (_: Exception) {}

        setContent { NavMobileApp(viewModel) }
        viewModel.refreshAll()
    }

    override fun onResume() {
        super.onResume()
        viewModel.onForeground()
    }

    override fun onDestroy() {
        try {
            connectivityManager?.unregisterNetworkCallback(networkCallback)
        } catch (_: Exception) {}
        super.onDestroy()
    }
}

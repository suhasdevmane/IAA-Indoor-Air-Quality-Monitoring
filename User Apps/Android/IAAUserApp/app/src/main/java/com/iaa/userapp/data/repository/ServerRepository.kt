package com.iaa.userapp.data.repository

import com.iaa.userapp.data.local.ServerPreferencesDataStore
import com.iaa.userapp.data.remote.IAAApiService
import com.iaa.userapp.data.remote.NetworkConnectivityObserver
import com.iaa.userapp.domain.model.ConnectivityStatus
import com.iaa.userapp.domain.model.Resource
import com.iaa.userapp.util.Constants
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import timber.log.Timber
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Single source of truth for server configuration and connectivity.
 * Combines DataStore preferences with Retrofit connection testing.
 */
@Singleton
class ServerRepository @Inject constructor(
    private val dataStore: ServerPreferencesDataStore,
    private val apiService: IAAApiService,
    private val connectivityObserver: NetworkConnectivityObserver
) {
    // ── Reactive server config ──

    val serverUrl: Flow<String> = dataStore.serverUrl
    val port: Flow<Int> = dataStore.port
    val timeout: Flow<Int> = dataStore.timeout

    val fullUrl: Flow<String> = combine(dataStore.serverUrl, dataStore.port) { url, port ->
        buildFullUrl(url, port)
    }

    val connectivity: Flow<ConnectivityStatus> = connectivityObserver.observe

    val isConnected: Flow<Boolean> = connectivity.map { it is ConnectivityStatus.Available }

    // ── Write operations ──

    suspend fun updateServerUrl(url: String) = dataStore.setServerUrl(url)
    suspend fun updatePort(port: Int) = dataStore.setPort(port)
    suspend fun updateTimeout(seconds: Int) = dataStore.setTimeout(seconds)
    suspend fun resetToDefaults() = dataStore.resetToDefaults()

    // ── Connection test ──

    suspend fun testConnection(url: String, port: Int): Resource<Int> {
        return try {
            val fullUrl = buildFullUrl(url, port)
            Timber.d("Testing connection to: $fullUrl")
            val response = apiService.testConnection(fullUrl)
            val code = response.code()
            Timber.d("Connection test result: HTTP $code")
            Resource.Success(code)
        } catch (e: Exception) {
            Timber.e(e, "Connection test failed")
            Resource.Error(e.message ?: "Connection failed", e)
        }
    }

    // ── Helpers ──

    fun isCurrentlyConnected(): Boolean = connectivityObserver.isCurrentlyConnected()
    fun getNetworkType(): String = connectivityObserver.getNetworkType()

    private fun buildFullUrl(url: String, port: Int): String {
        val base = url.trimEnd('/')
        return if (port == 443 || port == 80) base else "$base:$port"
    }
}

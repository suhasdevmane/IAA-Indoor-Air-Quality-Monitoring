package com.iaa.userapp.data.remote

import retrofit2.Response
import retrofit2.http.GET
import retrofit2.http.HEAD
import retrofit2.http.Url

/**
 * Retrofit API service. Currently used only for the connection test.
 * The main app UI is delivered via WebView, so no other endpoints are needed.
 */
interface IAAApiService {

    /**
     * Test whether the server is reachable.
     * Uses HEAD request for minimal bandwidth.
     */
    @HEAD
    suspend fun testConnection(@Url url: String): Response<Void>
}

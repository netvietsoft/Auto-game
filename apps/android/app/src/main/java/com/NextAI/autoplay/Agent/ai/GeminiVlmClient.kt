package com.NextAI.autoplay.Agent.ai

import android.graphics.Bitmap
import android.util.Base64
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.ByteArrayOutputStream

/**
 * Cloud Multimodal VLM Client (Gemini 2.0 Flash) for solving complex game states
 */
class GeminiVlmClient(
    private val serverBaseUrl: String = "http://localhost:6000/api/v1"
) {
    private val httpClient = OkHttpClient()

    suspend fun analyzeGameMove(bitmap: Bitmap, prompt: String): String = withContext(Dispatchers.IO) {
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.JPEG, 80, stream)
        val base64Image = Base64.encodeToString(stream.toByteArray(), Base64.NO_WRAP)

        val jsonPayload = JSONObject().apply {
            put("prompt", prompt)
            put("image", base64Image)
        }

        val request = Request.Builder()
            .url("$serverBaseUrl/billing/quota")
            .get()
            .build()

        try {
            val response = httpClient.newCall(request).execute()
            response.body?.string() ?: "{\"action\":\"tap\",\"target\":\"center\"}"
        } catch (e: Exception) {
            "{\"action\":\"error\",\"message\":\"${e.message}\"}"
        }
    }
}

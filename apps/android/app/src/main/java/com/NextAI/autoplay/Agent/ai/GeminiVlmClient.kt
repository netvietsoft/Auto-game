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
import java.util.concurrent.TimeUnit

/**
 * Unified Cloud Multimodal VLM Client (Gemini 2.0 Flash / OpenAI / xAI via NextAI Backend Gateway).
 * Trình khách VLM đa phương thức hợp nhất kết nối `POST /api/v1/agent/decide` dùng chung với Windows Agent (TASK-046).
 */
class GeminiVlmClient(
    private val serverBaseUrl: String = "http://10.0.2.2:6000/api/v1"
) {
    private val httpClient = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(10, TimeUnit.SECONDS)
        .writeTimeout(10, TimeUnit.SECONDS)
        .build()

    private val jsonMediaType = "application/json; charset=utf-8".toMediaType()

    /**
     * Send compressed screenshot + HUD context to Backend `/agent/decide` and receive a safe JSON action.
     * Gửi ảnh chụp màn hình nén + ngữ cảnh HUD lên Backend `/agent/decide` và nhận lệnh hành động an toàn.
     */
    suspend fun analyzeGameMove(
        bitmap: Bitmap,
        prompt: String,
        gameProfile: String = "generic_arpg_pc",
        hudState: JSONObject = JSONObject()
    ): String = withContext(Dispatchers.IO) {
        val stream = ByteArrayOutputStream()
        bitmap.compress(Bitmap.CompressFormat.JPEG, 72, stream)
        val base64Image = Base64.encodeToString(stream.toByteArray(), Base64.NO_WRAP)

        val jsonPayload = JSONObject().apply {
            put("game_profile", gameProfile)
            put("prompt", prompt)
            put("goal", prompt)
            put("screen_width", bitmap.width)
            put("screen_height", bitmap.height)
            put("frame_base64", base64Image)
            put("hud_state", hudState)
        }

        val request = Request.Builder()
            .url("${serverBaseUrl.trimEnd('/')}/agent/decide")
            .post(jsonPayload.toString().toRequestBody(jsonMediaType))
            .header("Accept", "application/json")
            .build()

        try {
            httpClient.newCall(request).execute().use { response ->
                val raw = response.body?.string()
                if (response.isSuccessful && !raw.isNullOrBlank()) {
                    raw
                } else {
                    JSONObject().apply {
                        put("success", false)
                        put("action", "wait")
                        put("http_status", response.code)
                        put("reason", "Backend Vision Gateway returned HTTP ${response.code}")
                    }.toString()
                }
            }
        } catch (e: Exception) {
            JSONObject().apply {
                put("success", false)
                put("action", "wait")
                put("reason", "Vision Gateway unreachable: ${e.message ?: "unknown error"}")
            }.toString()
        }
    }
}

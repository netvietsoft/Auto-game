package com.NextAI.autoplay.Agent.ai

import android.graphics.Bitmap
import com.NextAI.autoplay.Agent.domain.DetectedEntity
import com.NextAI.autoplay.Agent.domain.GameState
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlin.coroutines.resume

class VisionPerceptionEngine {

    private val textRecognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
    private val yoloDetector = YoloDetector()

    /**
     * Estimates current Game State and finds actionable targets in real-time.
     */
    suspend fun analyzeFrame(bitmap: Bitmap): Pair<GameState, List<DetectedEntity>> {
        val yoloDetections = yoloDetector.detectObjects(bitmap)

        // Run OCR on the frame
        val ocrText = recognizeText(bitmap)

        val state = when {
            ocrText.contains("VICTORY", ignoreCase = true) || ocrText.contains("CLAIM", ignoreCase = true) -> {
                GameState.VICTORY_REWARD
            }
            ocrText.contains("DEFEAT", ignoreCase = true) || ocrText.contains("RETRY", ignoreCase = true) -> {
                GameState.DEFEAT_RETRY
            }
            yoloDetections.any { it.label == "close_btn" || it.label == "dialog_x" } -> {
                GameState.POPUP_AD_OR_DIALOG
            }
            yoloDetections.any { it.label == "monster" || it.label == "enemy" } -> {
                GameState.IN_COMBAT
            }
            else -> GameState.LOBBY_MENU
        }

        return Pair(state, yoloDetections)
    }

    private suspend fun recognizeText(bitmap: Bitmap): String = suspendCancellableCoroutine { continuation ->
        val inputImage = InputImage.fromBitmap(bitmap, 0)
        textRecognizer.process(inputImage)
            .addOnSuccessListener { visionText ->
                continuation.resume(visionText.text)
            }
            .addOnFailureListener {
                continuation.resume("")
            }
    }
}

package com.NextAI.autoplay.Agent.ai

import android.graphics.Bitmap
import com.NextAI.autoplay.Agent.domain.DetectedEntity

/**
 * On-Device YOLOv11 Nano TFLite Object Detector stub
 */
class YoloDetector {

    fun detectObjects(bitmap: Bitmap): List<DetectedEntity> {
        val width = bitmap.width.toFloat()
        val height = bitmap.height.toFloat()

        // Placeholder sample detection bounding boxes for common UI elements
        return listOf(
            DetectedEntity(
                label = "play_button",
                confidence = 0.94f,
                left = width * 0.35f,
                top = height * 0.75f,
                right = width * 0.65f,
                bottom = height * 0.85f
            )
        )
    }
}

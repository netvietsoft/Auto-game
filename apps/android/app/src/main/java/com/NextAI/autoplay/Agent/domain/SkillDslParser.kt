package com.NextAI.autoplay.Agent.domain

import org.json.JSONObject

/**
 * SkillDslParser - Cross-Platform Game Skill Definition Parser
 * Trình phân tích cú pháp Skill DSL dạng JSON dùng chung giữa Android và Windows
 * 
 * Blueprint Reference: AI_Gaming_Agent_SaaS_V1_Master_Blueprint.txt - Section 23-27
 */
data class SkillRule(
    val ruleId: String,
    val whenState: String,
    val whenObject: String,
    val thenAction: String,
    val targetObject: String,
    val verifyAbsent: String? = null,
    val timeoutMs: Long = 2500L
)

data class GameSkillManifest(
    val skillId: String,
    val gameTitle: String,
    val version: String,
    val targetPlatform: String,
    val rules: List<SkillRule>
)

object SkillDslParser {

    fun parse(jsonString: String): GameSkillManifest {
        val root = JSONObject(jsonString)
        val manifest = root.getJSONObject("manifest")
        val skillId = manifest.getString("skill_id")
        val gameTitle = manifest.getString("game_title")
        val version = manifest.getString("version")
        val platform = manifest.optString("platform", "cross-platform")

        val rulesList = mutableListOf<SkillRule>()
        val rulesArray = root.optJSONArray("rules")
        if (rulesArray != null) {
            for (i in 0 until rulesArray.length()) {
                val rObj = rulesArray.getJSONObject(i)
                val ruleId = rObj.getString("rule_id")
                val whenObj = rObj.getJSONObject("when")
                val whenState = whenObj.optString("state", "ANY")
                val whenObject = whenObj.optString("object", "ANY")

                val thenObj = rObj.getJSONObject("then")
                val thenAction = thenObj.getString("action")
                val targetObject = thenObj.optString("target", whenObject)

                val verifyObj = rObj.optJSONObject("verify")
                val verifyAbsent = verifyObj?.optString("object_absent", null)
                val timeoutMs = verifyObj?.optLong("timeout_ms", 2500L) ?: 2500L

                rulesList.add(
                    SkillRule(
                        ruleId = ruleId,
                        whenState = whenState,
                        whenObject = whenObject,
                        thenAction = thenAction,
                        targetObject = targetObject,
                        verifyAbsent = verifyAbsent,
                        timeoutMs = timeoutMs
                    )
                )
            }
        }

        return GameSkillManifest(
            skillId = skillId,
            gameTitle = gameTitle,
            version = version,
            targetPlatform = platform,
            rules = rulesList
        )
    }
}

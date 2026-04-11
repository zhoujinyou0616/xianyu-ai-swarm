package com.zeelin.xianyu.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "strategies")
data class Strategy(
    @PrimaryKey
    val id: String,
    val type: Type,
    val enabled: Boolean = true,
    val autoReplyEnabled: Boolean = true,
    val quietHoursStart: String? = null, // "HH:mm"
    val quietHoursEnd: String? = null,
    val minConfidenceThreshold: Float = 0.7f,
    val messageFilters: List<String> = emptyList(),
    val replyTemplates: List<String> = emptyList(),
    val updatedAt: Long

) {
    enum class Type {
        MILD,
        AGGRESSIVE,
        EXPERT
    }
}

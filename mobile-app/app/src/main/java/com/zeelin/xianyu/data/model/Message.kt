package com.zeelin.xianyu.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "messages")
data class Message(
    @PrimaryKey
    val id: String,
    val conversationId: String,
    val sender: String,
    val content: String,
    val reply: String? = null,
    val replyType: String? = null, // "auto" or "manual"
    val timestamp: Long,
    val processed: Boolean = false,
    val trackType: String? = null,
    val confidence: Float? = null,
    val productId: String? = null,
    val synced: Boolean = false
)

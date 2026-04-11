package com.zeelin.xianyu.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "customers")
data class Customer(
    @PrimaryKey
    val id: String,
    val name: String,
    val avatar: String? = null,
    val firstContactTime: Long,
    val lastContactTime: Long,
    val totalMessages: Int = 0,
    val totalPurchases: Int = 0,
    val totalSpent: Float = 0f,
    val tags: List<String> = emptyList(),
    val notes: String? = null,
    val reputationScore: Int = 50, // 0-100
    val negotiationStyle: String? = null, // "mild", "aggressive", etc.
    val synced: Boolean = false
)

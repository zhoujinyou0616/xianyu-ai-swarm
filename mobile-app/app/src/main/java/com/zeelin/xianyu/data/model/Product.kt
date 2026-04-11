package com.zeelin.xianyu.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "products")
data class Product(
    @PrimaryKey
    val id: String,
    val accountId: String,
    val title: String,
    val description: String,
    val price: Float,
    val originalPrice: Float? = null,
    val images: List<String> = emptyList(),
    val tags: List<String> = emptyList(),
    val status: String = "active", // "active", "inactive", "sold"
    val viewCount: Int = 0,
    val favoriteCount: Int = 0,
    val publishTime: Long,
    val lastRefreshTime: Long? = null,
    val synced: Boolean = false
)

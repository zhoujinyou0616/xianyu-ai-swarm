package com.zeelin.xianyu.data.model

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "accounts")
data class Account(
    @PrimaryKey
    val id: String,
    val name: String,
    val xianyuUserId: String,
    val xianyuUsername: String,
    val isActive: Boolean = true,
    val createdAt: Long,
    val lastSyncTime: Long? = null
)

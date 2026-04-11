package com.zeelin.xianyu.data.local

import androidx.room.TypeConverter
import com.google.gson.Gson
import com.google.gson.reflect.TypeToken
import com.zeelin.xianyu.data.model.Strategy

class RoomTypeConverters {
    private val gson = Gson()

    @TypeConverter
    fun fromStringList(value: List<String>?): String {
        return gson.toJson(value ?: emptyList<String>())
    }

    @TypeConverter
    fun toStringList(value: String?): List<String> {
        if (value.isNullOrBlank()) {
            return emptyList()
        }
        val type = object : TypeToken<List<String>>() {}.type
        return gson.fromJson(value, type)
    }

    @TypeConverter
    fun fromStrategyType(value: Strategy.Type?): String? {
        return value?.name
    }

    @TypeConverter
    fun toStrategyType(value: String?): Strategy.Type? {
        if (value.isNullOrBlank()) {
            return null
        }
        return runCatching { Strategy.Type.valueOf(value) }.getOrNull()
    }
}

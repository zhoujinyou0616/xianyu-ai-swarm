package com.zeelin.xianyu.data.local

import androidx.room.*
import com.zeelin.xianyu.data.model.Strategy
import kotlinx.coroutines.flow.Flow

@Dao
interface StrategyDao {
    @Query("SELECT * FROM strategies LIMIT 1")
    fun getCurrentStrategy(): Flow<Strategy?>

    @Query("SELECT * FROM strategies WHERE id = :id")
    suspend fun getStrategyById(id: String): Strategy?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertStrategy(strategy: Strategy)

    @Update
    suspend fun updateStrategy(strategy: Strategy)

    @Delete
    suspend fun deleteStrategy(strategy: Strategy)
}

package com.zeelin.xianyu.data.local

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.TypeConverters
import com.zeelin.xianyu.data.model.Account
import com.zeelin.xianyu.data.model.Customer
import com.zeelin.xianyu.data.model.Message
import com.zeelin.xianyu.data.model.Product
import com.zeelin.xianyu.data.model.Strategy

@Database(
    entities = [
        Message::class,
        Customer::class,
        Product::class,
        Account::class,
        Strategy::class
    ],
    version = 1,
    exportSchema = false
)
@TypeConverters(RoomTypeConverters::class)
abstract class AppDatabase : RoomDatabase() {
    abstract fun messageDao(): MessageDao
    abstract fun customerDao(): CustomerDao
    abstract fun productDao(): ProductDao
    abstract fun accountDao(): AccountDao
    abstract fun strategyDao(): StrategyDao
}

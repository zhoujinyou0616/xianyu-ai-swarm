package com.zeelin.xianyu.di

import com.zeelin.xianyu.data.repository.*
import com.zeelin.xianyu.data.local.MessageDao
import com.zeelin.xianyu.data.local.CustomerDao
import com.zeelin.xianyu.data.local.ProductDao
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object RepositoryModule {

    @Provides
    @Singleton
    fun provideMessageRepository(
        messageDao: MessageDao
    ): MessageRepository {
        return MessageRepository(messageDao)
    }

    @Provides
    @Singleton
    fun provideCustomerRepository(
        customerDao: CustomerDao
    ): CustomerRepository {
        return CustomerRepository(customerDao)
    }

    @Provides
    @Singleton
    fun provideProductRepository(
        productDao: ProductDao
    ): ProductRepository {
        return ProductRepository(productDao)
    }

    @Provides
    @Singleton
    fun provideStatsRepository(
        messageDao: MessageDao,
        customerDao: CustomerDao,
        bridgeClient: com.zeelin.xianyu.client.BridgeClient
    ): StatsRepository {
        return StatsRepository(messageDao, customerDao, bridgeClient)
    }
}

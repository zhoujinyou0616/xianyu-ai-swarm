package com.zeelin.xianyu.di

import android.content.Context
import com.zeelin.xianyu.client.BridgeClient
import com.zeelin.xianyu.client.OpenClawClient
import com.zeelin.xianyu.service.AutoReplyEngine
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object AppModule {

    @Provides
    @Singleton
    fun provideOpenClawClient(): OpenClawClient {
        return OpenClawClient()
    }

    @Provides
    @Singleton
    fun provideBridgeClient(): BridgeClient {
        return BridgeClient()
    }

    @Provides
    @Singleton
    fun provideAutoReplyEngine(
        @ApplicationContext context: Context,
        openClawClient: OpenClawClient,
        messageRepository: com.zeelin.xianyu.data.repository.MessageRepository
    ): AutoReplyEngine {
        return AutoReplyEngine(context, openClawClient, messageRepository)
    }
}

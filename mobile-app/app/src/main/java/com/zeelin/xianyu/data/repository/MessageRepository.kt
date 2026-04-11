package com.zeelin.xianyu.data.repository

import com.zeelin.xianyu.data.local.MessageDao
import com.zeelin.xianyu.data.model.Message
import kotlinx.coroutines.flow.Flow
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class MessageRepository @Inject constructor(
    private val messageDao: MessageDao
) {
    fun getAllMessages(): Flow<List<Message>> = messageDao.getAllMessages()

    fun getMessagesByConversation(conversationId: String): Flow<List<Message>> =
        messageDao.getMessagesByConversation(conversationId)

    fun getUnprocessedMessages(): Flow<List<Message>> = messageDao.getUnprocessedMessages()

    suspend fun getUnsyncedMessages(): List<Message> = messageDao.getUnsyncedMessages()

    suspend fun insertMessage(message: Message) = messageDao.insertMessage(message)

    suspend fun insertMessages(messages: List<Message>) = messageDao.insertMessages(messages)

    suspend fun updateMessage(message: Message) = messageDao.updateMessage(message)

    suspend fun markAsSynced(id: String) = messageDao.markAsSynced(id)

    suspend fun deleteMessage(id: String) = messageDao.deleteMessage(id)

    suspend fun deleteConversation(conversationId: String) =
        messageDao.deleteConversation(conversationId)

    fun getProcessedMessageCount(): Flow<Int> = messageDao.getProcessedMessageCount()

    fun getAutoReplyCount(): Flow<Int> = messageDao.getAutoReplyCount()
}

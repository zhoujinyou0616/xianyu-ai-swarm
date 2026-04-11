package com.zeelin.xianyu.data.local

import androidx.room.*
import com.zeelin.xianyu.data.model.Message
import kotlinx.coroutines.flow.Flow

@Dao
interface MessageDao {
    @Query("SELECT * FROM messages ORDER BY timestamp DESC")
    fun getAllMessages(): Flow<List<Message>>

    @Query("SELECT * FROM messages WHERE conversationId = :conversationId ORDER BY timestamp DESC")
    fun getMessagesByConversation(conversationId: String): Flow<List<Message>>

    @Query("SELECT * FROM messages WHERE processed = 0 ORDER BY timestamp ASC")
    fun getUnprocessedMessages(): Flow<List<Message>>

    @Query("SELECT * FROM messages WHERE synced = 0")
    suspend fun getUnsyncedMessages(): List<Message>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertMessage(message: Message)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertMessages(messages: List<Message>)

    @Update
    suspend fun updateMessage(message: Message)

    @Query("UPDATE messages SET synced = 1 WHERE id = :id")
    suspend fun markAsSynced(id: String)

    @Query("DELETE FROM messages WHERE id = :id")
    suspend fun deleteMessage(id: String)

    @Query("DELETE FROM messages WHERE conversationId = :conversationId")
    suspend fun deleteConversation(conversationId: String)

    @Query("SELECT COUNT(*) FROM messages WHERE processed = 1")
    fun getProcessedMessageCount(): Flow<Int>

    @Query("SELECT COUNT(*) FROM messages WHERE replyType = 'auto'")
    fun getAutoReplyCount(): Flow<Int>
}

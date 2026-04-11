package com.zeelin.xianyu.data.repository

import com.zeelin.xianyu.client.BridgeClient
import com.zeelin.xianyu.data.local.CustomerDao
import com.zeelin.xianyu.data.local.MessageDao
import com.zeelin.xianyu.client.DailyStats
import com.zeelin.xianyu.client.SummaryStats
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.FlowCollector
import kotlinx.coroutines.flow.combine
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class StatsRepository @Inject constructor(
    private val messageDao: MessageDao,
    private val customerDao: CustomerDao,
    private val bridgeClient: BridgeClient
) {
    fun getTodayStats(): Flow<TodayStats> = combine(
        messageDao.getProcessedMessageCount(),
        messageDao.getAutoReplyCount()
    ) { totalMessages, autoReplies ->
        TodayStats(
            totalMessages = totalMessages,
            aiReplies = autoReplies,
            manualReplies = totalMessages - autoReplies
        )
    }

    suspend fun getDailyStatsFromBridge(
        accountId: String? = null,
        date: String? = null
    ): Result<DailyStats> {
        return bridgeClient.getDailyStats(accountId, date)
    }

    suspend fun getSummaryStatsFromBridge(): Result<SummaryStats> {
        return bridgeClient.getSummaryStats()
    }

    fun getTopCustomers(): Flow<TopCustomersStats> =
        customerDao.getTopSpenders().let { flow ->
            // Transform to stats format
            object : Flow<TopCustomersStats> {
                override suspend fun collect(collector: FlowCollector<TopCustomersStats>) {
                    flow.collect { customers ->
                        collector.emit(TopCustomersStats(customers))
                    }
                }
            }
        }
}

data class TodayStats(
    val totalMessages: Int,
    val aiReplies: Int,
    val manualReplies: Int
)

data class TopCustomersStats(
    val customers: List<com.zeelin.xianyu.data.model.Customer>
)

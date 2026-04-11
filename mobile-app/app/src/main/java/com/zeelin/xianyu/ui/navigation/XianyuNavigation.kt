package com.zeelin.xianyu.ui.navigation

import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.ChatBubbleOutline
import androidx.compose.material.icons.filled.Dashboard
import androidx.compose.material.icons.filled.ManageAccounts
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import com.zeelin.xianyu.ui.screens.AccountsScreen
import com.zeelin.xianyu.ui.screens.AiReplyScreen
import com.zeelin.xianyu.ui.screens.ChatDetailScreen
import com.zeelin.xianyu.ui.screens.MessagesScreen
import com.zeelin.xianyu.ui.screens.OverviewScreen

sealed class Screen(
    val route: String,
    val label: String,
) {
    data object Overview : Screen("overview", "概览")
    data object Messages : Screen("messages", "消息")
    data object AiReply : Screen("ai_reply", "AI回复")
    data object Accounts : Screen("accounts", "账号")
    data object ChatDetail : Screen("chat_detail/{accountId}/{conversationId}/{peerUserId}/{peerLabel}", "详情") {
        fun createRoute(
            accountId: String,
            conversationId: String,
            peerUserId: String,
            peerLabel: String,
        ) = "chat_detail/$accountId/$conversationId/$peerUserId/$peerLabel"
    }
}

private val topLevelScreens = listOf(
    Screen.Overview,
    Screen.Messages,
    Screen.AiReply,
    Screen.Accounts,
)

@Composable
fun XianyuNavigation() {
    val navController = rememberNavController()
    val currentBackStack by navController.currentBackStackEntryAsState()
    val currentRoute = currentBackStack?.destination?.route
    val showBottomBar = currentRoute?.startsWith("chat_detail/") != true

    Scaffold(
        bottomBar = {
            if (showBottomBar) {
                NavigationBar {
                    topLevelScreens.forEach { screen ->
                        val selected = currentRoute == screen.route
                        NavigationBarItem(
                            selected = selected,
                            onClick = {
                                navController.navigate(screen.route) {
                                    popUpTo(navController.graph.startDestinationId) { saveState = true }
                                    launchSingleTop = true
                                    restoreState = true
                                }
                            },
                            icon = {
                                val icon: ImageVector = when (screen) {
                                    Screen.Overview -> Icons.Default.Dashboard
                                    Screen.Messages -> Icons.Default.ChatBubbleOutline
                                    Screen.AiReply -> Icons.Default.AutoAwesome
                                    Screen.Accounts -> Icons.Default.ManageAccounts
                                    Screen.ChatDetail -> Icons.Default.ChatBubbleOutline
                                }
                                Icon(icon, contentDescription = screen.label)
                            },
                            label = { Text(screen.label) },
                        )
                    }
                }
            }
        },
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = Screen.Overview.route,
            modifier = Modifier.padding(innerPadding),
        ) {
            composable(Screen.Overview.route) {
                OverviewScreen()
            }
            composable(Screen.Messages.route) {
                MessagesScreen(navController = navController)
            }
            composable(Screen.AiReply.route) {
                AiReplyScreen()
            }
            composable(Screen.Accounts.route) {
                AccountsScreen()
            }
            composable(
                route = Screen.ChatDetail.route,
                arguments = listOf(
                    navArgument("accountId") { type = NavType.StringType },
                    navArgument("conversationId") { type = NavType.StringType },
                    navArgument("peerUserId") { type = NavType.StringType },
                    navArgument("peerLabel") { type = NavType.StringType },
                ),
            ) {
                ChatDetailScreen(navController = navController)
            }
        }
    }
}

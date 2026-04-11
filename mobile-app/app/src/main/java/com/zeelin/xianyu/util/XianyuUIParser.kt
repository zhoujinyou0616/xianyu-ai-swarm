package com.zeelin.xianyu.util

import android.view.accessibility.AccessibilityNodeInfo
import timber.log.Timber

object XianyuUIParser {

    // Known Xianyu resource IDs (may need updates after app updates)
    private const val XIANYU_INPUT_ID = "com.taobao.idlefish:id/chat_input_edittext"
    private const val XIANYU_SEND_BTN_ID = "com.taobao.idlefish:id/chat_send_btn"
    private const val XIANYU_MESSAGE_LIST_ID = "com.taobao.idlefish:id/chat_message_list"
    private const val XIANYU_PRODUCT_CARD_ID = "com.taobao.idlefish:id/product_card"

    data class ChatUI(
        val messageList: AccessibilityNodeInfo?,
        val inputBox: AccessibilityNodeInfo?,
        val sendButton: AccessibilityNodeInfo?,
        val productCard: AccessibilityNodeInfo?,
        val peerName: AccessibilityNodeInfo?
    )

    data class XianyuMessage(
        val text: String,
        val timestamp: Long?,
        val isIncoming: Boolean,
        val senderName: String?
    )

    fun parseChatScreen(root: AccessibilityNodeInfo): ChatUI {
        return ChatUI(
            messageList = findMessageList(root),
            inputBox = findInputBox(root),
            sendButton = findSendButton(root),
            productCard = findProductCard(root),
            peerName = findPeerName(root)
        )
    }

    fun findInputBox(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        // Strategy 1: By resource-id
        var node = findNodeByResourceId(root, XIANYU_INPUT_ID)
        if (node != null) {
            Timber.d("Found input box by resource-id")
            return node
        }

        // Strategy 2: By class and hint text
        node = findNodeByClassNameAndHint(root, "android.widget.EditText", "请输入")
        if (node != null) {
            Timber.d("Found input box by class and hint")
            return node
        }

        // Strategy 3: By Editable class
        node = findNodeByClassName(root, "android.widget.EditText")
        if (node != null) {
            Timber.d("Found input box by EditText class")
            return node
        }

        Timber.w("Could not find input box")
        return null
    }

    fun findSendButton(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        // Strategy 1: By resource-id
        var node = findNodeByResourceId(root, XIANYU_SEND_BTN_ID)
        if (node != null) {
            Timber.d("Found send button by resource-id")
            return node
        }

        // Strategy 2: By text "发送"
        node = findNodeByText(root, "发送")
        if (node != null && node.isClickable) {
            Timber.d("Found send button by text")
            return node
        }

        // Strategy 3: By button class with send-related text
        node = findNodeByClassNameAndTextContains(root, "android.widget.Button", "发送")
        if (node != null) {
            Timber.d("Found send button by class and text")
            return node
        }

        Timber.w("Could not find send button")
        return null
    }

    private fun findMessageList(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        var node = findNodeByResourceId(root, XIANYU_MESSAGE_LIST_ID)
        if (node != null) return node

        node = findNodeByClassName(root, "androidx.recyclerview.widget.RecyclerView")
        if (node != null) return node

        node = findNodeByClassName(root, "android.widget.ListView")
        return node
    }

    private fun findProductCard(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        return findNodeByResourceId(root, XIANYU_PRODUCT_CARD_ID)
    }

    private fun findPeerName(root: AccessibilityNodeInfo): AccessibilityNodeInfo? {
        // Try to find a TextView that looks like a name
        // Usually at the top of the chat screen
        val nodes = root.findAccessibilityNodeInfosByText("")
        for (node in nodes) {
            if (node.className == "android.widget.TextView" && node.text?.length?.let { it > 0 } == true) {
                // This is a heuristic - might need refinement
                val parent = node.parent
                if (parent != null && parent.className.toString().contains("ActionBar")) {
                    return node
                }
            }
        }
        return null
    }

    fun extractMessages(messageList: AccessibilityNodeInfo): List<XianyuMessage> {
        val messages = mutableListOf<XianyuMessage>()

        try {
            for (i in 0 until messageList.childCount) {
                val child = messageList.getChild(i) ?: continue

                // Each message is usually in a container
                val textNodes = child.findAccessibilityNodeInfosByText("")
                for (textNode in textNodes) {
                    if (textNode.className == "android.widget.TextView") {
                        val text = textNode.text?.toString() ?: continue
                        if (text.isNotBlank()) {
                            // Determine if incoming or outgoing based on position or other markers
                            val isIncoming = isIncomingMessage(child)
                            messages.add(
                                XianyuMessage(
                                    text = text,
                                    timestamp = null, // Would need to parse from timestamp node
                                    isIncoming = isIncoming,
                                    senderName = null
                                )
                            )
                        }
                    }
                }
            }
        } catch (e: Exception) {
            Timber.e(e, "Error extracting messages")
        }

        return messages
    }

    private fun isIncomingMessage(node: AccessibilityNodeInfo): Boolean {
        // Heuristic: Check if the message is on the left or right side
        // This is a simplified check - real implementation would need more logic
        val bounds = android.graphics.Rect()
        node.getBoundsInScreen(bounds)
        val screenWidth = android.content.res.Resources.getSystem().displayMetrics.widthPixels
        return bounds.left < screenWidth / 2
    }

    fun isChatScreen(root: AccessibilityNodeInfo): Boolean {
        // Check if we're on the Xianyu chat screen
        val hasInputBox = findInputBox(root) != null
        val hasSendButton = findSendButton(root) != null
        return hasInputBox && hasSendButton
    }

    fun isProductDetailScreen(root: AccessibilityNodeInfo): Boolean {
        // Check for product detail indicators
        // Price field, buy button, product images, etc.
        val hasPrice = root.findAccessibilityNodeInfosByText("¥").isNotEmpty()
        val hasBuyButton = findNodeByText(root, "我想要") != null ||
                          findNodeByText(root, "购买") != null

        return hasPrice && hasBuyButton
    }

    fun isPublishScreen(root: AccessibilityNodeInfo): Boolean {
        // Check for publish screen indicators
        val hasTitleInput = findNodeByResourceId(root, "com.taobao.idlefish:id/publish_title_input") != null
        val hasDescInput = findNodeByResourceId(root, "com.taobao.idlefish:id/publish_desc_input") != null
        val hasPublishBtn = findNodeByText(root, "发布") != null

        return hasTitleInput || hasDescInput || hasPublishBtn
    }

    // Helper functions
    private fun findNodeByResourceId(
        root: AccessibilityNodeInfo,
        resourceId: String
    ): AccessibilityNodeInfo? {
        val nodes = root.findAccessibilityNodeInfosByViewId(resourceId)
        return if (nodes.isNotEmpty()) nodes[0] else null
    }

    private fun findNodeByText(
        root: AccessibilityNodeInfo,
        text: String
    ): AccessibilityNodeInfo? {
        val nodes = root.findAccessibilityNodeInfosByText(text)
        return if (nodes.isNotEmpty()) nodes[0] else null
    }

    private fun findNodeByClassName(
        root: AccessibilityNodeInfo,
        className: String
    ): AccessibilityNodeInfo? {
        return searchNodeByClassName(root, className)
    }

    private fun searchNodeByClassName(
        node: AccessibilityNodeInfo?,
        className: String
    ): AccessibilityNodeInfo? {
        if (node == null) return null

        if (node.className == className) {
            return node
        }

        for (i in 0 until node.childCount) {
            val child = node.getChild(i)
            val found = searchNodeByClassName(child, className)
            if (found != null) return found
        }

        return null
    }

    private fun findNodeByClassNameAndHint(
        root: AccessibilityNodeInfo,
        className: String,
        hint: String
    ): AccessibilityNodeInfo? {
        return searchNodeByClassNameAndHint(root, className, hint)
    }

    private fun searchNodeByClassNameAndHint(
        node: AccessibilityNodeInfo?,
        className: String,
        hint: String
    ): AccessibilityNodeInfo? {
        if (node == null) return null

        if (node.className == className) {
            val hintText = node.hintText?.toString() ?: ""
            if (hintText.contains(hint)) {
                return node
            }
        }

        for (i in 0 until node.childCount) {
            val child = node.getChild(i)
            val found = searchNodeByClassNameAndHint(child, className, hint)
            if (found != null) return found
        }

        return null
    }

    private fun findNodeByClassNameAndTextContains(
        root: AccessibilityNodeInfo,
        className: String,
        text: String
    ): AccessibilityNodeInfo? {
        return searchNodeByClassNameAndText(root, className, text)
    }

    private fun searchNodeByClassNameAndText(
        node: AccessibilityNodeInfo?,
        className: String,
        text: String
    ): AccessibilityNodeInfo? {
        if (node == null) return null

        if (node.className == className) {
            val nodeText = node.text?.toString() ?: ""
            if (nodeText.contains(text)) {
                return node
            }
        }

        for (i in 0 until node.childCount) {
            val child = node.getChild(i)
            val found = searchNodeByClassNameAndText(child, className, text)
            if (found != null) return found
        }

        return null
    }
}

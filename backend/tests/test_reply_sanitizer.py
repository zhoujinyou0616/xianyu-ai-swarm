"""
Tests for the reply sanitizer — ensures LLM analysis / prompt content
is never sent to customers.
"""

from xianyu_bridge.pipeline.sanitizer import sanitize_reply, safe_fallback_reply


# ── Actual leaked messages from production logs ──────────────────────

LEAKED_MESSAGES = [
    # Full glm-5 analysis output that was sent to a customer
    (
        "\n1. **分析请求：**\n"
        "- 买家出价190元，低于底线价199元\n"
        "- 当前是第2轮议价\n"
        "- 策略：小幅让步\n\n"
        "2. **角色：** 闲鱼卖家的议价助手\n\n"
        "3. **定价策略：** 记住底线价，181元"
    ),
    # Markdown headers from negotiate.txt
    (
        "## 核心原则\n"
        "- 你是一个真实的闲鱼卖家，不是 AI\n"
        "- 坚守底线价！低于 181 元坚决不卖\n"
        "- 挂牌价 199 元，最低可接受 181 元"
    ),
    # Bold labels from prompt template
    "**议价策略：** 买家出价 < 底线价：坚决拒绝",
    "**角色：** 闲鱼卖家的议价助手，帮卖家和买家讨价还价",
    "**核心原则：** 不暴露AI身份",
    "**当前情况：** 商品Java面试辅导，挂牌价199元，底线价181元",
    "**定价策略：** 记住底线价，不要低于181元",
    # Numbered analysis format
    (
        "\n1. **分析请求：** 买家想要砍价到190元\n"
        "2. **策略：** 先观察买家的诚意\n"
        "3. **回复：** 给一个小的让步"
    ),
    # Internal instructions leaking
    "不要暴露AI身份，坚守底线价，低于181元坚决不卖",
    "你不是AI，坚守底线价！低于 181 元坚决不卖，说话像真人",
    "议价助手提醒：注意底线价 181 元，不要暴露",
    # Price strategy keywords
    "底线价是181元，最低可接受181元，坚决不卖",
    # Template placeholders (raw template text)
    (
        "商品：{product_title}\n"
        "挂牌价：{listing_price} 元\n"
        "底线价：{floor_price} 元"
    ),
]


class TestSanitizeReplyBlocksLeaks:
    """All known leaked message patterns must be blocked."""

    def test_blocks_all_leaked_messages(self):
        for idx, msg in enumerate(LEAKED_MESSAGES):
            result = sanitize_reply(msg)
            assert not result.clean, (
                f"Leaked message #{idx} was NOT blocked: {msg[:80]}..."
            )
            assert result.reason, f"No reason given for blocked message #{idx}"


class TestSanitizeReplyAllowsNormalReplies:
    """Normal seller replies must pass through cleanly."""

    NORMAL_REPLIES = [
        "可以的，190元我这边能给，您直接拍就行。",
        "这个价真的做不了，再低就亏了。",
        "在的，你直接说。",
        "还在的，可以直接拍。",
        "可以，拍下后我这边马上跟进。",
        "这件价格已经压得很实在了，185元这边先给您保留。",
        "看您诚心要，这边可以给到 190 元，再低就比较难做了。",
        "质量这块你可以放心，你要是关心细节我给你说具体一点。",
        "可以，我跟你说具体一点。你最关心的是配置、使用方法还是区别？",
        "在的，你说具体一点我帮你看看。",
        "这个主要还是看内容和交付，不是单看一个数字。",
        "赠品这边要看当前活动和库存，我不能先口头答应你。",
        "这是线上交付，不用等快递，拍下后我给你安排。",
        "可以发的，具体发货我这边会及时安排。",
        "没问题，你直接拍，我这边看到后马上跟进。",
        "你说的是Java面试辅导吗？具体想了解哪方面，我跟你说清楚。",
        "这边目前是实价，你要是诚心要，我可以按规则再帮你看看。",
        "这个价是按现在的内容和交付定的，不是随便报个低价。",
    ]

    def test_allows_all_normal_replies(self):
        for idx, reply in enumerate(self.NORMAL_REPLIES):
            result = sanitize_reply(reply)
            assert result.clean, (
                f"Normal reply #{idx} was incorrectly blocked "
                f"(reason={result.reason}): {reply}"
            )


class TestSanitizeReplyEdgeCases:
    """Edge cases and adversarial inputs."""

    def test_empty_string_passes(self):
        assert sanitize_reply("").clean

    def test_short_normal_passes(self):
        assert sanitize_reply("在的").clean

    def test_price_mention_allowed(self):
        assert sanitize_reply("199元，可以直接拍。").clean
        assert sanitize_reply("最低185元了").clean

    def test_analysis_with_chinese_number_dot(self):
        text = "1、先看看诚意\n2、给个小让步\n可以的190元给你"
        # This should pass — it's not using **bold** markdown analysis format
        assert sanitize_reply(text).clean

    def test_mixed_normal_and_leak(self):
        # Even if mixed with normal text, the presence of leaked patterns
        # should trigger blocking
        text = "可以的，190元。但是记住**议价策略：**底线价181元"
        assert not sanitize_reply(text).clean

    def test_deep_analysis_numbered(self):
        text = "1. **推理：**\n买家出价190，高于底线"
        assert not sanitize_reply(text).clean

    def test_markdown_header_current_situation(self):
        text = "## 当前情况\n- 商品：Java面试辅导"
        assert not sanitize_reply(text).clean

    def test_floored_price_keyword(self):
        text = "floor_price是181元"
        assert not sanitize_reply(text).clean


class TestSafeFallbackReply:
    """Fallback replies must be natural and safe."""

    def test_negotiation_fallback(self):
        reply = safe_fallback_reply("negotiation", "leaked stuff")
        assert "确认" in reply
        assert "leaked" not in reply

    def test_deep_fallback(self):
        reply = safe_fallback_reply("deep", "leaked stuff")
        assert "确认" in reply or "稍等" in reply
        assert "leaked" not in reply

    def test_fast_fallback(self):
        reply = safe_fallback_reply("fast", "leaked stuff")
        assert "在的" in reply or "看看" in reply
        assert "leaked" not in reply

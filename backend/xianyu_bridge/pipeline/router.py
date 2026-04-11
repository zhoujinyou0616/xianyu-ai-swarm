"""
Router - 意图路由

两级策略：正则快速匹配（<2ms） + LLM 语义分类（低置信度时降级）。
"""

import re
from dataclasses import dataclass
from typing import Literal

from ..negotiation import BargainIntentResult


@dataclass
class IntentResult:
    """意图识别结果"""
    intent: str  # 意图类型
    track: Literal["fast", "negotiation", "deep"]  # 处理轨道
    confidence: float  # 置信度 0.0-1.0


class Router:
    """意图路由器（正则 + LLM 双层）"""

    # 正则模式（高优先级，<2ms）
    INTENT_PATTERNS = {
        "complaint": [
            r"退款|退货|投诉|差评|假货|骗子|欺诈",
            r"质量问题|坏了|损坏|不匹配|描述不符",
            r"退钱|还钱|赔偿|太差|垃圾|骗人|举报",
        ],
        "negotiation": [
            r"便宜|少点|优惠|砍价|最低|能\d+.*元",
            r" discount| off |减|折",
            r"能.*便宜|再低|还可以.*低|最低多少",
            r"小刀|刀一下|还能少|再少点",
            r"\d+.*可以吗|\d+.*行不行|\d+.*卖不卖|能\d+|可以\d+",
            r"\d+.*就买|诚心.*\d+|\d+.*成交",
            r"想\d+|\d+想\d+|给我\d+|给个价|你给.*价",
        ],
        "greeting": [r"你好|在吗|嗨|您好|hello|hi|哈喽|老板|哥|姐"],
        "availability": [r"还在吗|有货吗|出了吗|卖了吗|还在卖", r"还有吗|库存|现货"],
        "price_inquiry": [r"多少钱|什么价|报价|怎么卖|价格", r"多少钱.*钱|售价"],
        "shipping": [r"包邮|快递|发货|物流|运费|邮费", r"什么时候发货|几天到|哪里发货"],
        "quality": [r"成色|质量|瑕疵|真假|几成新", r"全新|99新|95新|9成新|二手"],
        "purchase": [r"拍了|下单了|要了|买了|我要", r"怎么买|如何购买|哪里拍"],
        "tech_inquiry": [
            r"参数|配置|规格|尺寸|重量|材质",
            r"怎么用|怎么操作|使用方法|教程",
            r"和.*区别|对比|哪个好|区别|差异",
            r"支持.*吗|兼容|适配|匹配",
            r"功率|电压|频率|续航|电池|充电",
            r"型号|版本|代数|接口|协议",
        ],
    }

    # LLM 分类 Prompt
    CLASSIFY_PROMPT = """你是一个闲鱼消息意图分类器。根据买家消息判断意图，只返回一个 JSON：
{"intent":"<type>","confidence":<0-1>}

可选 intent:
- greeting: 打招呼/闲聊
- price_inquiry: 询问价格
- negotiation: 议价/砍价
- availability: 问是否有货
- shipping: 问快递/发货
- quality: 问成色/真假
- tech_inquiry: 问技术参数/使用方法/商品对比
- purchase: 表示要买/已下单
- complaint: 投诉/退款/退货
- unknown: 无法判断

只输出 JSON，不要其他内容。

买家消息：{text}"""

    DEFAULT_INTENT = "unknown"
    LLM_THRESHOLD = 0.50  # 正则置信度低于此值时触发 LLM

    def __init__(self, llm=None):
        """
        Args:
            llm: LLMProvider 实例（可选，为 None 时纯正则模式）
        """
        self.llm = llm

    def route(
        self,
        text: str,
        bargain_result: BargainIntentResult | None = None,
    ) -> IntentResult:
        """路由消息到处理轨道（同步正则优先）"""
        if not text or not text.strip():
            return IntentResult(intent=self.DEFAULT_INTENT, track="fast", confidence=0.0)

        if bargain_result is not None:
            if bargain_result.is_bargain:
                return IntentResult(
                    intent="negotiation",
                    track="negotiation",
                    confidence=max(bargain_result.confidence, 0.7),
                )
            result = self._regex_route(text, include_negotiation=False)
        else:
            result = self._regex_route(text, include_negotiation=True)

        # 第一级：正则快速匹配
        # 高置信度直接返回
        if result.confidence >= self.LLM_THRESHOLD:
            return result

        # 第二级：LLM 语义分类（仅在有 LLM 时）
        if self.llm:
            try:
                llm_result = self._llm_route(text)
                if (
                    llm_result
                    and llm_result.confidence > result.confidence
                    and not (
                        bargain_result is not None
                        and not bargain_result.is_bargain
                        and llm_result.intent == "negotiation"
                    )
                ):
                    return llm_result
            except Exception:
                pass  # LLM 失败不影响主流程

        return result

    def _regex_route(self, text: str, include_negotiation: bool = True) -> IntentResult:
        """正则路由"""
        # complaint 最高优先
        for pattern in self.INTENT_PATTERNS["complaint"]:
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="complaint", track="deep", confidence=0.95)

        # negotiation 第二
        if include_negotiation:
            for pattern in self.INTENT_PATTERNS["negotiation"]:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent="negotiation", track="negotiation", confidence=0.85)

        # tech_inquiry 第三
        for pattern in self.INTENT_PATTERNS.get("tech_inquiry", []):
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="tech_inquiry", track="fast", confidence=0.80)

        # shipping/price_inquiry/purchase 第四（高于 greeting，避免"老板包邮吗"被误判）
        high_priority = ["shipping", "price_inquiry", "purchase", "availability", "quality"]
        for intent in high_priority:
            for pattern in self.INTENT_PATTERNS.get(intent, []):
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent=intent, track="fast", confidence=0.80)

        # greeting 第五（纯打招呼才匹配）
        for pattern in self.INTENT_PATTERNS.get("greeting", []):
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="greeting", track="fast", confidence=0.80)

        # 其他意图兜底
        for intent, patterns in self.INTENT_PATTERNS.items():
            if intent in ("complaint", "negotiation", "tech_inquiry", "shipping",
                          "price_inquiry", "purchase", "availability", "quality", "greeting"):
                continue
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent=intent, track="fast", confidence=0.80)

        return IntentResult(intent=self.DEFAULT_INTENT, track="fast", confidence=0.25)

    def _llm_route(self, text: str) -> IntentResult | None:
        """LLM 语义路由"""
        import json
        import asyncio

        prompt = self.CLASSIFY_PROMPT.format(text=text)

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return None  # 不在 async 上下文中阻塞
            reply = loop.run_until_complete(
                self.llm.generate_fast([{"role": "user", "content": prompt}])
            )
        except RuntimeError:
            return None

        # 解析 JSON
        try:
            # 清理 markdown 代码块
            reply = reply.strip()
            if reply.startswith("```"):
                reply = reply.split("\n", 1)[-1].rsplit("```", 1)[0]
            data = json.loads(reply)
            intent = data.get("intent", self.DEFAULT_INTENT)
            confidence = min(float(data.get("confidence", 0.5)), 1.0)
        except (json.JSONDecodeError, ValueError):
            return None

        # 映射到 track
        track_map = {
            "complaint": "deep",
            "negotiation": "negotiation",
        }
        track = track_map.get(intent, "fast")

        return IntentResult(intent=intent, track=track, confidence=confidence)

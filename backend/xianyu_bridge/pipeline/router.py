"""
Router - 意图路由

两级策略：正则快速匹配（<2ms）+ LLM 语义分类（低置信度时兜底）。
"""

from __future__ import annotations

import asyncio
import json
import re
from dataclasses import dataclass
from typing import Literal

from ..negotiation import BargainIntentResult


@dataclass
class IntentResult:
    """意图识别结果。"""

    intent: str
    track: Literal["fast", "negotiation", "deep"]
    confidence: float


class Router:
    """意图路由器（正则 + LLM 双层）。"""

    INTENT_PATTERNS = {
        "complaint": [
            r"退款|退货|投诉|差评|假货|骗子|欺诈",
            r"质量问题|坏了|损坏|不匹配|描述不符",
            r"还钱|赔偿|太差|垃圾|骗人|举报",
        ],
        "negotiation": [
            r"便宜|少点|优惠|砍价|最低",
            r"小刀|刀一刀|还能少|再少点",
            r"\d+\s*(元|块)?\s*可以吗",
            r"\d+\s*(元|块)?\s*行不行",
            r"\d+\s*(元|块)?\s*卖不卖",
            r"\d+\s*(元|块)?\s*就买",
            r"给我\s*\d+",
            r"想要\d+",
        ],
        "greeting": [
            r"你好|在吗|嗨|您好|hello|hi|老板|哈喽|哈啰",
        ],
        "availability": [
            r"还在吗|有货吗|出了吗|卖了吗|还在卖",
            r"还有吗|库存|现货",
        ],
        "price_inquiry": [
            r"多少钱|什么价|报价|怎么卖|价格",
            r"售价|标价|卖多少",
        ],
        "price_objection": [
            r"太贵了|有点贵|贵了点|贵一点|不值这个价|这个价高了",
            r"能便宜一点吗|还能便宜点吗|再便宜点|便宜一点行吗",
            r"价格太高|这个价格高|这个有点贵",
        ],
        "gift_request": [
            r"送.*礼物|送.*赠品|送点什么|有赠品吗|能送.*吗",
            r"送个.*挂件|送个.*贴纸|送我点东西",
        ],
        "delivery_request": [
            r"发.*教程|发.*文本|发.*txt|发.*资料|发.*文件|发.*文档",
            r"直接发.*给我|把.*发我|给我发.*教程|给我发.*资料",
        ],
        "emotion_probe": [
            r"是不是挺贵|你这个挺贵|这也太贵|太便宜了吧|是不是太便宜",
            r"靠谱吗|值不值|真的假的",
        ],
        "shipping": [
            r"包邮|快递|发货|物流|运费|邮费",
            r"什么时候发货|几天到|哪里发货",
        ],
        "quality": [
            r"成色|质量|瑕疵|真假|几成新",
            r"全新|99新|95新|9成新|二手",
        ],
        "purchase": [
            r"拍了|下单了|要了|买了|我要",
            r"怎么拍|如何购买|哪里拍",
        ],
        "tech_inquiry": [
            r"参数|配置|规格|尺寸|重量|材质",
            r"怎么用|怎么操作|使用方法|教程",
            r"和.*区别|对比|哪个好|差异",
            r"支持.*吗|兼容|适配|匹配",
            r"功率|电压|频率|续航|电池|充电",
            r"型号|版本|代数|接口|协议",
            r"介绍|都有哪些|包含.*吗|有什么|哪些服务|具体.*内容",
            r"详情|详细|明细|清单|目录",
        ],
    }

    CLASSIFY_PROMPT = """你是一个闲鱼消息意图分类器。根据买家消息判断意图，只返回一个 JSON：
{"intent":"<type>","confidence":<0-1>}

可选 intent:
- greeting: 打招呼或闲聊
- price_inquiry: 询问价格
- price_objection: 觉得价格贵/嫌贵，但不一定给出明确出价
- negotiation: 议价/砍价/明确出价
- availability: 问是否有货
- shipping: 问快递/发货
- quality: 问成色/真假/质量
- gift_request: 询问赠品/礼物/加送福利
- delivery_request: 索要教程/文本/资料/文件等交付内容
- emotion_probe: 对价格、价值、靠谱程度做试探或评价
- tech_inquiry: 问技术参数/使用方法/商品对比
- purchase: 表示要买/已下单
- complaint: 投诉/退款/退货
- unknown: 无法判断

只输出 JSON，不要其他内容。
买家消息：{text}"""

    DEFAULT_INTENT = "unknown"
    LLM_THRESHOLD = 0.50

    def __init__(self, llm=None):
        self.llm = llm

    def route(
        self,
        text: str,
        bargain_result: BargainIntentResult | None = None,
    ) -> IntentResult:
        """路由消息到处理轨道。"""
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

        if result.confidence >= self.LLM_THRESHOLD:
            return result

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
                pass

        return result

    def _regex_route(self, text: str, include_negotiation: bool = True) -> IntentResult:
        for pattern in self.INTENT_PATTERNS["complaint"]:
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="complaint", track="deep", confidence=0.95)

        if include_negotiation:
            for pattern in self.INTENT_PATTERNS["negotiation"]:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent="negotiation", track="negotiation", confidence=0.85)

        for pattern in self.INTENT_PATTERNS["tech_inquiry"]:
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="tech_inquiry", track="fast", confidence=0.80)

        for intent in ("price_objection", "gift_request", "delivery_request", "emotion_probe"):
            for pattern in self.INTENT_PATTERNS[intent]:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent=intent, track="fast", confidence=0.82)

        for intent in ("shipping", "price_inquiry", "purchase", "availability", "quality"):
            for pattern in self.INTENT_PATTERNS[intent]:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent=intent, track="fast", confidence=0.80)

        for pattern in self.INTENT_PATTERNS["greeting"]:
            if re.search(pattern, text, re.IGNORECASE):
                return IntentResult(intent="greeting", track="fast", confidence=0.80)

        for intent, patterns in self.INTENT_PATTERNS.items():
            if intent in {
                "complaint",
                "negotiation",
                "tech_inquiry",
                "price_objection",
                "gift_request",
                "delivery_request",
                "emotion_probe",
                "shipping",
                "price_inquiry",
                "purchase",
                "availability",
                "quality",
                "greeting",
            }:
                continue
            for pattern in patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    return IntentResult(intent=intent, track="fast", confidence=0.80)

        return IntentResult(intent=self.DEFAULT_INTENT, track="fast", confidence=0.25)

    def _llm_route(self, text: str) -> IntentResult | None:
        prompt = self.CLASSIFY_PROMPT.format(text=text)

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                return None
            reply = loop.run_until_complete(
                self.llm.generate_fast([{"role": "user", "content": prompt}])
            )
        except RuntimeError:
            return None

        try:
            cleaned = reply.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.split("\n", 1)[-1].rsplit("```", 1)[0]
            data = json.loads(cleaned)
            intent = data.get("intent", self.DEFAULT_INTENT)
            confidence = min(float(data.get("confidence", 0.5)), 1.0)
        except (json.JSONDecodeError, ValueError, TypeError):
            return None

        track = "deep" if intent == "complaint" else "negotiation" if intent == "negotiation" else "fast"
        return IntentResult(intent=intent, track=track, confidence=confidence)

"""
outreach_agent.py — 人格化增长 Agent

为所有"流失风险"用户生成个性化触达文案。
发送者人设：Hops & Echo 酒吧主理人，资深精酿玩家，温和热诚，像老朋友聊天。
"""

import os
import json
import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

# ── 数据结构 ──────────────────────────────────────────────────────────────────

@dataclass
class UserProfile:
    """传入 Agent 的用户画像"""
    user_id: int
    name: str
    archetype: str          # 如 "IPA Purist"、"Barrel-Aged Whale"
    favorite_style: str     # 首选风格，如 "IPA"
    average_spend: float    # 客单价（美元）
    strategy_type: str      # 如 "new_arrival_alert"


@dataclass
class OutreachResult:
    """Agent 输出结果"""
    user_id: int
    name: str
    archetype: str
    strategy_type: str
    reasoning: str   # 为什么采用这种沟通角度（PM 策略思考）
    message: str     # 正式触达文案


# ── Prompt 模板 ───────────────────────────────────────────────────────────────

# 四种策略的补充上下文，帮助模型理解每种策略的核心诉求
_STRATEGY_CONTEXT: dict[str, str] = {
    "new_arrival_alert":    "刚到了一款他可能感兴趣的新酒，不打折，靠风味吸引",
    "exclusive_experience": "珍稀酒款私享活动邀请，强调稀缺感和身份认同，绝不提折扣",
    "frequency_reward":     "买二赠一券，频次和价格敏感型用户，用实惠留住习惯",
    "discovery_offer":      "推荐一款他没试过的冷门风格，附首次体验优惠，用新奇感钩住探索欲",
}

_SYSTEM_PROMPT = """你是 Hops & Echo 精酿酒吧的主理人。
你是一个资深精酿玩家，温和、热诚，跟老顾客之间的关系就像多年好友。
你正在给久未露面的老顾客发一条私信，就像在微信上随手发的那种，
绝不像群发营销短信，也不要有任何推销腔。
要体现你对精酿文化的理解，语气自然真实。"""

_USER_PROMPT_TEMPLATE = """请为以下用户生成一条个性化触达内容，以 JSON 格式返回。

用户信息：
- 姓名：{name}
- 消费画像：{archetype}（{archetype_desc}）
- 最常喝的风格：{favorite_style}
- 平均消费：${average_spend:.2f}
- 本次触达策略：{strategy_context}

输出格式（严格 JSON，不要有多余内容）：
{{
  "reasoning": "1-2句中文，解释为什么针对这个用户采用这种沟通角度，体现 PM 策略思考",
  "message": "2-4句中文，正式的触达文案，像老朋友微信私信，绝不像营销短信"
}}"""

# 各 archetype 的简短描述，放入 prompt 帮助模型理解
_ARCHETYPE_DESC: dict[str, str] = {
    "IPA Purist":       "只喝 IPA，追风味不追价格",
    "Barrel-Aged Whale": "偏爱桶陈精品，消费力强，看重稀缺体验",
    "Lager Loyalist":   "高频次、预算敏感，用量和实惠留住他",
    "Explorer":         "好奇心强，喜欢尝试各种风格",
}

# ── 回退模板（数据缺失时使用）────────────────────────────────────────────────

_FALLBACK_REASONING = "用户偏好数据不完整，无法针对性分析，回退至通用老朋友问候，避免发出空洞文案。"
_FALLBACK_MESSAGE_TEMPLATE = (
    "嘿 {name}，好久不见！"
    "最近吧台换了几款新酒，风格挺多的，有你感兴趣的可能。"
    "有空来坐坐？"
)


# ── LLM 后端（真实 / Mock）────────────────────────────────────────────────────

class _MockLLM:
    """
    没有 ZHIPUAI_API_KEY 时使用的本地 Mock。
    返回结构完整但内容固定的占位文案，方便开发调试。
    """

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        # 解析 user_prompt 里的姓名，让 mock 输出稍有区分
        name = "老朋友"
        for line in user_prompt.split("\n"):
            if "姓名：" in line:
                name = line.split("姓名：")[-1].strip()
                break

        mock_result = {
            "reasoning": f"[Mock] {name} 的偏好数据已获取，策略角度基于其消费画像匹配，真实调用智谱 AI 后将生成个性化分析。",
            "message": f"[Mock] {name}，好久不见！吧台最近来了几款你可能会喜欢的新酒，下次有空来聊聊？",
        }
        return json.dumps(mock_result, ensure_ascii=False)


class _ZhipuLLM:
    """封装智谱 AI GLM-4 调用"""

    def __init__(self, api_key: str):
        # 懒导入，避免没安装 zhipuai 时报错
        from zhipuai import ZhipuAI
        self._client = ZhipuAI(api_key=api_key)

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        response = self._client.chat.completions.create(
            model="glm-4",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            temperature=0.8,   # 稍高温度让文案更有人情味
            max_tokens=512,
        )
        return response.choices[0].message.content


def _get_llm():
    """根据环境变量决定使用真实 LLM 还是 Mock"""
    api_key = os.getenv("ZHIPUAI_API_KEY", "").strip()
    if api_key:
        logger.info("已检测到 ZHIPUAI_API_KEY，使用智谱 AI GLM-4")
        return _ZhipuLLM(api_key)
    else:
        logger.warning("未设置 ZHIPUAI_API_KEY，使用 MockLLM（仅供开发调试）")
        return _MockLLM()


# ── 核心 Agent ────────────────────────────────────────────────────────────────

class OutreachAgent:
    """
    为流失风险用户生成个性化触达文案。
    实例化一次后可复用，内部持有 LLM 客户端。
    """

    def __init__(self):
        self._llm = _get_llm()

    def generate_for_user(self, profile: UserProfile) -> OutreachResult:
        """为单个用户生成触达结果"""

        # 容错：数据缺失时回退到通用模板
        if not profile.name or not profile.archetype or not profile.favorite_style:
            logger.warning(
                "用户 %d 偏好数据不完整（name=%r archetype=%r style=%r），回退通用模板",
                profile.user_id, profile.name, profile.archetype, profile.favorite_style,
            )
            return OutreachResult(
                user_id=profile.user_id,
                name=profile.name or "顾客",
                archetype=profile.archetype or "Unknown",
                strategy_type=profile.strategy_type,
                reasoning=_FALLBACK_REASONING,
                message=_FALLBACK_MESSAGE_TEMPLATE.format(name=profile.name or "老朋友"),
            )

        archetype_desc = _ARCHETYPE_DESC.get(profile.archetype, "精酿爱好者")
        strategy_context = _STRATEGY_CONTEXT.get(profile.strategy_type, "常规问候")

        user_prompt = _USER_PROMPT_TEMPLATE.format(
            name=profile.name,
            archetype=profile.archetype,
            archetype_desc=archetype_desc,
            favorite_style=profile.favorite_style,
            average_spend=profile.average_spend,
            strategy_context=strategy_context,
        )

        try:
            raw = self._llm.generate(_SYSTEM_PROMPT, user_prompt)
            # 清理模型可能输出的 markdown 代码块包裹
            raw = raw.strip()
            if raw.startswith("```"):
                raw = raw.split("```")[1]
                if raw.startswith("json"):
                    raw = raw[4:]
            data = json.loads(raw)
            reasoning = data.get("reasoning", "").strip()
            message = data.get("message", "").strip()

            # 再次容错：解析结果为空则回退
            if not reasoning or not message:
                raise ValueError("模型返回字段为空")

        except Exception as exc:
            logger.error("用户 %d 文案生成失败（%s），回退通用模板", profile.user_id, exc)
            reasoning = _FALLBACK_REASONING
            message = _FALLBACK_MESSAGE_TEMPLATE.format(name=profile.name)

        return OutreachResult(
            user_id=profile.user_id,
            name=profile.name,
            archetype=profile.archetype,
            strategy_type=profile.strategy_type,
            reasoning=reasoning,
            message=message,
        )

    def generate_for_all(self, profiles: list[UserProfile]) -> list[OutreachResult]:
        """批量生成，顺序调用（避免并发超速）"""
        results = []
        for p in profiles:
            results.append(self.generate_for_user(p))
        return results

import logging
from fastapi import FastAPI, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from datetime import date

from app.database import engine, get_db, Base
from app import models
from app.churn import is_at_risk, get_archetype, get_strategy, STRATEGY_MATRIX
from app import analytics
from app.outreach_agent import OutreachAgent, UserProfile

logging.basicConfig(level=logging.INFO)

# 应用启动时创建所有表
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Hops & Echo API", version="0.1.0")

# OutreachAgent 全局单例（持有 LLM 客户端，避免重复初始化）
_agent = OutreachAgent()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

@app.get("/users", summary="List all users with their segment label")
def list_users(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "favorite_styles": u.get_favorite_styles(),
            "last_visit_date": u.last_visit_date,
            "average_spend": u.average_spend,
            "total_visits": u.total_visits,
            "segment": u.segment,
        }
        for u in users
    ]


@app.get("/users/{user_id}", summary="Get a single user with their order history")
def get_user(user_id: int, db: Session = Depends(get_db)):
    u = db.get(models.User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return {
        "id": u.id,
        "name": u.name,
        "favorite_styles": u.get_favorite_styles(),
        "last_visit_date": u.last_visit_date,
        "average_spend": u.average_spend,
        "total_visits": u.total_visits,
        "segment": u.segment,
        "orders": [
            {
                "id": o.id,
                "date": o.date,
                "beer_name": o.beer_name,
                "style": o.style,
                "price": o.price,
            }
            for o in sorted(u.orders, key=lambda o: o.date, reverse=True)
        ],
    }


@app.get("/segments", summary="Return counts for each customer segment")
def segment_summary(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    segments: dict[str, int] = {}
    for u in users:
        segments[u.segment] = segments.get(u.segment, 0) + 1
    return segments


# ---------------------------------------------------------------------------
# Churn
# ---------------------------------------------------------------------------

@app.get("/churn/at-risk", summary="List at-risk users with their assigned strategy")
def at_risk_users(db: Session = Depends(get_db)):
    users = db.query(models.User).all()
    result = []
    for u in users:
        if not is_at_risk(u.last_visit_date):
            continue
        primary_style = u.get_favorite_styles()[0]
        strategy = get_strategy(primary_style)
        result.append({
            "id": u.id,
            "name": u.name,
            "archetype": strategy.archetype,
            "last_visit_date": u.last_visit_date,
            "days_since_visit": (date.today() - u.last_visit_date).days if u.last_visit_date else None,
            "average_spend": u.average_spend,
            "strategy": {
                "type": strategy.strategy_type,
                "display_name": strategy.display_name,
                "growth_lever": strategy.growth_lever,
                "has_coupon": strategy.has_coupon,
                "coupon_value": strategy.coupon_value,
            },
        })
    return result


@app.get("/churn/strategy-matrix", summary="Return the full strategy decision matrix")
def strategy_matrix():
    return {
        archetype: {
            "strategy_type": s.strategy_type,
            "display_name": s.display_name,
            "growth_lever": s.growth_lever,
            "has_coupon": s.has_coupon,
            "coupon_value": s.coupon_value,
            "assumed_conversion_rate": s.conversion_rate,
        }
        for archetype, s in STRATEGY_MATRIX.items()
    }


# ---------------------------------------------------------------------------
# Campaigns
# ---------------------------------------------------------------------------

@app.get("/campaigns/results", summary="List all simulated campaign results")
def campaign_results(db: Session = Depends(get_db)):
    rows = db.query(models.CampaignResult).all()
    return [
        {
            "id": r.id,
            "user_id": r.user_id,
            "strategy_type": r.strategy_type,
            "message_sent_at": r.message_sent_at,
            "converted": r.converted,
            "coupon_redeemed": r.coupon_redeemed,
            "subsequent_7d_visit": r.subsequent_7d_visit,
        }
        for r in rows
    ]


@app.get("/campaigns/analytics", summary="转化率、优惠券核销率、7日回访率及各策略 ROI")
def campaign_analytics(db: Session = Depends(get_db)):
    rows = db.query(models.CampaignResult).all()
    if not rows:
        return {"detail": "暂无活动数据，请先运行 simulate_campaign.py"}

    users = {u.id: u.average_spend for u in db.query(models.User).all()}
    return analytics.full_report(rows, users)


# ---------------------------------------------------------------------------
# 个性化触达文案（Step 3 — OutreachAgent）
# ---------------------------------------------------------------------------

def _build_profiles(db: Session) -> list[UserProfile]:
    """从数据库读取所有流失风险用户，构建 UserProfile 列表"""
    users = db.query(models.User).all()
    profiles = []
    for u in users:
        if not is_at_risk(u.last_visit_date):
            continue
        styles = u.get_favorite_styles()
        primary_style = styles[0] if styles else ""
        strategy = get_strategy(primary_style)
        profiles.append(UserProfile(
            user_id=u.id,
            name=u.name,
            archetype=strategy.archetype,
            favorite_style=primary_style,
            average_spend=u.average_spend,
            strategy_type=strategy.strategy_type,
        ))
    return profiles


@app.get("/campaigns/messages", summary="为流失风险用户生成个性化触达文案（含策略推理）")
def campaign_messages(
    db: Session = Depends(get_db),
    limit: int = Query(default=10, ge=1, le=100, description="最多生成几条，默认 10"),
):
    profiles = _build_profiles(db)
    if not profiles:
        return {"detail": "当前没有流失风险用户"}
    results = _agent.generate_for_all(profiles[:limit])
    return [
        {
            "user_id":       r.user_id,
            "name":          r.name,
            "archetype":     r.archetype,
            "strategy_type": r.strategy_type,
            "reasoning":     r.reasoning,
            "message":       r.message,
        }
        for r in results
    ]


@app.get("/campaigns/messages/{user_id}", summary="预览单个用户的个性化触达文案")
def campaign_message_single(user_id: int, db: Session = Depends(get_db)):
    u = db.get(models.User, user_id)
    if not u:
        raise HTTPException(status_code=404, detail="用户不存在")
    if not is_at_risk(u.last_visit_date):
        raise HTTPException(status_code=400, detail="该用户不在流失风险名单中")

    styles = u.get_favorite_styles()
    primary_style = styles[0] if styles else ""
    strategy = get_strategy(primary_style)
    profile = UserProfile(
        user_id=u.id,
        name=u.name,
        archetype=strategy.archetype,
        favorite_style=primary_style,
        average_spend=u.average_spend,
        strategy_type=strategy.strategy_type,
    )
    r = _agent.generate_for_user(profile)
    return {
        "user_id":       r.user_id,
        "name":          r.name,
        "archetype":     r.archetype,
        "strategy_type": r.strategy_type,
        "reasoning":     r.reasoning,
        "message":       r.message,
    }

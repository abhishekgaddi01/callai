from datetime import datetime, timedelta, timezone
from typing import List
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.call import CallLog, CallStatus, CallSchedule
from backend.app.schemas.analytics import (
    AnalyticsSummaryResponse,
    StatusCount,
    LanguageDistribution,
    TrendPoint
)

router = APIRouter()

@router.get("/summary", response_model=AnalyticsSummaryResponse)
async def get_analytics_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Generates authentic analytics directly from the user's call history."""
    # Total calls and average duration
    total_calls_res = await db.execute(
        select(func.count(CallLog.id), func.avg(CallLog.duration_seconds)).where(
            CallLog.user_id == current_user.id
        )
    )
    row = total_calls_res.first()
    total_calls = row[0] or 0
    avg_duration = round(float(row[1] or 0.0), 1)

    # Completed calls for rate
    comp_res = await db.execute(
        select(func.count(CallLog.id)).where(
            CallLog.user_id == current_user.id,
            CallLog.status == CallStatus.COMPLETED
        )
    )
    completed_calls = comp_res.scalar() or 0
    completion_rate = round((completed_calls / total_calls * 100.0), 1) if total_calls > 0 else 0.0

    # Status distribution
    status_query = await db.execute(
        select(CallLog.status, func.count(CallLog.id))
        .where(CallLog.user_id == current_user.id)
        .group_by(CallLog.status)
    )
    status_distribution = [
        StatusCount(status=str(st), count=cnt)
        for st, cnt in status_query.all()
    ]

    # Language distribution from schedules
    lang_query = await db.execute(
        select(CallSchedule.language, func.count(CallSchedule.id))
        .where(CallSchedule.user_id == current_user.id)
        .group_by(CallSchedule.language)
    )
    language_distribution = [
        LanguageDistribution(language=lg or "en", count=cnt)
        for lg, cnt in lang_query.all()
    ]
    if not language_distribution:
        language_distribution = [LanguageDistribution(language="en", count=0)]

    # Activity trend over past 7 days
    now = datetime.now(timezone.utc)
    trend = []
    for i in range(6, -1, -1):
        target_day = now - timedelta(days=i)
        day_date = target_day.strftime("%Y-%m-%d")
        day_start = datetime(target_day.year, target_day.month, target_day.day, 0, 0, 0, tzinfo=timezone.utc)
        day_end = day_start + timedelta(days=1)
        
        # Calculate real logs for day
        completed_day_res = await db.execute(
            select(func.count(CallLog.id)).where(
                CallLog.user_id == current_user.id,
                CallLog.status == CallStatus.COMPLETED,
                CallLog.created_at >= day_start,
                CallLog.created_at < day_end
            )
        )
        failed_day_res = await db.execute(
            select(func.count(CallLog.id)).where(
                CallLog.user_id == current_user.id,
                CallLog.status == CallStatus.FAILED,
                CallLog.created_at >= day_start,
                CallLog.created_at < day_end
            )
        )
        sched_day_res = await db.execute(
            select(func.count(CallSchedule.id)).where(
                CallSchedule.user_id == current_user.id,
                CallSchedule.created_at >= day_start,
                CallSchedule.created_at < day_end
            )
        )
        trend.append(
            TrendPoint(
                date=day_date,
                calls_scheduled=sched_day_res.scalar() or 0,
                calls_completed=completed_day_res.scalar() or 0,
                calls_failed=failed_day_res.scalar() or 0
            )
        )

    return AnalyticsSummaryResponse(
        total_calls_all_time=total_calls,
        completion_rate_percent=completion_rate,
        average_duration_seconds=avg_duration,
        status_distribution=status_distribution,
        language_distribution=language_distribution,
        activity_trend=trend
    )

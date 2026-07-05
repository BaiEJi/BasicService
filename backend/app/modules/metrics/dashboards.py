"""Metrics 自定义大盘 API。

Dashboard CRUD + Panel CRUD。大盘是持久化的监控视图,
每个大盘包含多个 Panel(图表卡片),每个 Panel 一条 PromQL 查询。
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.deps import get_current_user
from app.modules.metrics.models import Dashboard, Panel
from app.modules.metrics.schemas import (
    DashboardCreate,
    DashboardDetailResponse,
    DashboardResponse,
    DashboardUpdate,
    PanelCreate,
    PanelResponse,
    PanelUpdate,
)
from basic_tool.errors import AppError
from basic_tool.errors.codes import CommonErrors

dashboards_router = APIRouter(prefix="/api/metrics/v1/dashboards", tags=["metrics-dashboards"])
panels_router = APIRouter(prefix="/api/metrics/v1/panels", tags=["metrics-panels"])


# ============================================================
# Dashboard CRUD
# ============================================================


@dashboards_router.get("", response_model=list[DashboardResponse])
async def list_dashboards(
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """列出所有大盘（按更新时间降序）。"""
    result = await db.execute(select(Dashboard).order_by(Dashboard.updated_at.desc()))
    return result.scalars().all()


@dashboards_router.post("", response_model=DashboardResponse, status_code=201)
async def create_dashboard(
    data: DashboardCreate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建大盘。"""
    if not data.name.strip():
        raise AppError("VALIDATION_ERROR", "大盘名称不能为空", 400)

    existing = await db.execute(select(Dashboard).where(Dashboard.name == data.name))
    if existing.scalar_one_or_none() is not None:
        raise CommonErrors.RESOURCE_ALREADY_EXISTS(
            resource="Dashboard", resource_id=data.name
        )

    dash = Dashboard(**data.model_dump())
    db.add(dash)
    await db.commit()
    await db.refresh(dash)
    return dash


@dashboards_router.get("/{dashboard_id}", response_model=DashboardDetailResponse)
async def get_dashboard(
    dashboard_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取大盘详情（含 panels）。"""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dash = result.scalar_one_or_none()
    if dash is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Dashboard", resource_id=str(dashboard_id)
        )

    panels_result = await db.execute(
        select(Panel).where(Panel.dashboard_id == dashboard_id).order_by(Panel.position)
    )
    panels = panels_result.scalars().all()

    return {
        **{c.name: getattr(dash, c.name) for c in dash.__table__.columns},
        "panels": panels,
    }


@dashboards_router.put("/{dashboard_id}", response_model=DashboardResponse)
async def update_dashboard(
    dashboard_id: int,
    data: DashboardUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新大盘。"""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dash = result.scalar_one_or_none()
    if dash is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Dashboard", resource_id=str(dashboard_id)
        )

    update_data = data.model_dump(exclude_unset=True)
    if "name" in update_data:
        if not update_data["name"].strip():
            raise AppError("VALIDATION_ERROR", "大盘名称不能为空", 400)
        if update_data["name"] != dash.name:
            dup = await db.execute(
                select(Dashboard).where(Dashboard.name == update_data["name"])
            )
            if dup.scalar_one_or_none() is not None:
                raise CommonErrors.RESOURCE_ALREADY_EXISTS(
                    resource="Dashboard", resource_id=update_data["name"]
                )

    for key, val in update_data.items():
        setattr(dash, key, val)

    await db.commit()
    await db.refresh(dash)
    return dash


@dashboards_router.delete("/{dashboard_id}", status_code=204)
async def delete_dashboard(
    dashboard_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除大盘（级联删除其下所有 Panel）。"""
    result = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    dash = result.scalar_one_or_none()
    if dash is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Dashboard", resource_id=str(dashboard_id)
        )

    # 应用层级联:先删 panels 再删 dashboard
    panels = await db.execute(
        select(Panel).where(Panel.dashboard_id == dashboard_id)
    )
    for panel in panels.scalars().all():
        await db.delete(panel)

    await db.delete(dash)
    await db.commit()


# ============================================================
# Panel CRUD
# ============================================================


@panels_router.post("", response_model=PanelResponse, status_code=201)
async def create_panel(
    data: PanelCreate,
    dashboard_id: int = Query(..., description="所属大盘 ID"),
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """给指定大盘添加 Panel。"""
    if not data.title.strip():
        raise AppError("VALIDATION_ERROR", "Panel 标题不能为空", 400)
    if not data.query.strip():
        raise AppError("VALIDATION_ERROR", "PromQL 查询不能为空", 400)

    # 检查大盘存在
    dash = await db.execute(select(Dashboard).where(Dashboard.id == dashboard_id))
    if dash.scalar_one_or_none() is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Dashboard", resource_id=str(dashboard_id)
        )

    # 自动计算 position（放到末尾）
    if data.position == 0:
        max_pos_result = await db.execute(
            select(func.max(Panel.position)).where(Panel.dashboard_id == dashboard_id)
        )
        max_pos = max_pos_result.scalar_one()
        data.position = (max_pos if max_pos is not None else -1) + 1

    panel = Panel(dashboard_id=dashboard_id, **data.model_dump())
    db.add(panel)
    await db.commit()
    await db.refresh(panel)
    return panel


@panels_router.put("/{panel_id}", response_model=PanelResponse)
async def update_panel(
    panel_id: int,
    data: PanelUpdate,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """更新 Panel。"""
    result = await db.execute(select(Panel).where(Panel.id == panel_id))
    panel = result.scalar_one_or_none()
    if panel is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Panel", resource_id=str(panel_id)
        )

    update_data = data.model_dump(exclude_unset=True)
    if "title" in update_data and not update_data["title"].strip():
        raise AppError("VALIDATION_ERROR", "Panel 标题不能为空", 400)
    if "query" in update_data and not update_data["query"].strip():
        raise AppError("VALIDATION_ERROR", "PromQL 查询不能为空", 400)

    for key, val in update_data.items():
        setattr(panel, key, val)

    await db.commit()
    await db.refresh(panel)
    return panel


@panels_router.delete("/{panel_id}", status_code=204)
async def delete_panel(
    panel_id: int,
    current_user=Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """删除 Panel。"""
    result = await db.execute(select(Panel).where(Panel.id == panel_id))
    panel = result.scalar_one_or_none()
    if panel is None:
        raise CommonErrors.RESOURCE_NOT_FOUND(
            resource="Panel", resource_id=str(panel_id)
        )

    await db.delete(panel)
    await db.commit()

"""Home (device) registration and management endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, engine
from app.models import Home
from app.schemas import HomeCreate, HomeOut, HomeUpdate
from app.device_tables import ensure_device_table, rename_device_table, drop_device_table

router = APIRouter(prefix="/api/homes", tags=["Homes"])


@router.get("/", response_model=List[HomeOut])
async def list_homes(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).order_by(Home.registered_at))
    return result.scalars().all()


@router.post("/", response_model=HomeOut, status_code=201)
async def register_home(body: HomeCreate, db: AsyncSession = Depends(get_db)):
    existing = await db.execute(select(Home).where(Home.device_id == body.device_id))
    if existing.scalar_one_or_none():
        raise HTTPException(400, "Device already registered")
    home = Home(**body.model_dump())
    db.add(home)
    await db.commit()
    await db.refresh(home)
    # Create the per-device readings table
    await ensure_device_table(engine, body.device_id)
    return home


@router.get("/{device_id}", response_model=HomeOut)
async def get_home(device_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")
    return home


@router.put("/{device_id}", response_model=HomeOut)
async def update_home(device_id: str, body: HomeUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    updates = body.model_dump(exclude_unset=True)
    if not updates:
        return home

    new_device_id = updates.get("device_id")
    if new_device_id:
        new_device_id = new_device_id.strip().lower()
        updates["device_id"] = new_device_id
        if new_device_id != home.device_id:
            existing = await db.execute(select(Home).where(Home.device_id == new_device_id))
            if existing.scalar_one_or_none():
                raise HTTPException(400, "Device already registered")

            try:
                await rename_device_table(engine, home.device_id, new_device_id)
            except Exception as exc:
                await db.rollback()
                raise HTTPException(400, f"Could not rename device table: {exc}")

    for field, value in updates.items():
        setattr(home, field, value)

    await db.commit()
    await db.refresh(home)
    return home


@router.delete("/{device_id}")
async def delete_home(device_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Home).where(Home.device_id == device_id))
    home = result.scalar_one_or_none()
    if not home:
        raise HTTPException(404, "Home not found")

    try:
        await drop_device_table(engine, home.device_id)
    except Exception as exc:
        raise HTTPException(400, f"Could not drop device table: {exc}")

    await db.delete(home)
    await db.commit()
    return {"deleted": True, "device_id": device_id}

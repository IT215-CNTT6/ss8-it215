import re
from fastapi import FastAPI, HTTPException, Status as HttpStatus
from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum

class AssetStatus(str, Enum):
    READY = "READY"
    ALLOCATED = "ALLOCATED"
    REPAIRING = "REPAIRING"
    SCRAPPED = "SCRAPPED"

class AssetOut(BaseModel):
    id: int
    serial_number: str
    model: str
    stock_available: int
    status: AssetStatus

class AssetCreateUpdate(BaseModel):
    serial_number: str = Field(...)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: AssetStatus

class AllocationOut(BaseModel):
    id: int
    asset_id: int
    employee_email: str
    allocated_quantity: int
    start_date: str
    duration_months: int

class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str
    allocated_quantity: int = Field(..., gt=0)
    start_date: str = Field(...)
    duration_months: int = Field(..., ge=1, le=12)


app = FastAPI(title="IT Asset & Allocation Management API")

EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"

assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"}
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12
    }
]


@app.get("/assets", response_model=list[AssetOut])
def get_assets(
    keyword: Optional[str] = None,
    status: Optional[AssetStatus] = None,
    min_stock: Optional[int] = None
):
    filtered_assets = assets

    if keyword:
        keyword_lower = keyword.lower()
        filtered_assets = [
            a for a in filtered_assets
            if keyword_lower in a["serial_number"].lower() or keyword_lower in a["model"].lower()
        ]

    if status:
        filtered_assets = [a for a in filtered_assets if a["status"] == status.value]

    if min_stock is not None:
        filtered_assets = [a for a in filtered_assets if a["stock_available"] >= min_stock]

    return filtered_assets


@app.get("/assets/{asset_id}", response_model=AssetOut)
def get_asset(asset_id: int):
    for asset in assets:
        if asset["id"] == asset_id:
            return asset
    raise HTTPException(status_code=404, detail="Asset not found")


@app.post("/assets", response_model=AssetOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_asset(asset_data: AssetCreateUpdate):
    for a in assets:
        if a["serial_number"].upper() == asset_data.serial_number.upper():
            raise HTTPException(
                status_code=400, 
                detail=f"Serial number '{asset_data.serial_number}' already exists in the system."
            )

    new_id = max([a["id"] for a in assets], default=0) + 1

    new_asset = {
        "id": new_id,
        "serial_number": asset_data.serial_number.upper(),
        "model": asset_data.model,
        "stock_available": asset_data.stock_available,
        "status": asset_data.status.value
    }
    assets.append(new_asset)
    return new_asset


@app.put("/assets/{asset_id}", response_model=AssetOut)
def update_asset(asset_id: int, asset_data: AssetCreateUpdate):
    target_asset = None
    for a in assets:
        if a["id"] == asset_id:
            target_asset = a
            break

    if not target_asset:
        raise HTTPException(status_code=404, detail="Asset not found")

    for a in assets:
        if a["id"] != asset_id and a["serial_number"].upper() == asset_data.serial_number.upper():
            raise HTTPException(
                status_code=400, 
                detail=f"Serial number '{asset_data.serial_number}' already exists in another asset."
            )

    target_asset["serial_number"] = asset_data.serial_number.upper()
    target_asset["model"] = asset_data.model
    target_asset["stock_available"] = asset_data.stock_available
    target_asset["status"] = asset_data.status.value

    return target_asset


@app.delete("/assets/{asset_id}")
def delete_asset(asset_id: int):
    global assets
    for i, a in enumerate(assets):
        if a["id"] == asset_id:
            assets.pop(i)
            return {"message": f"Asset with ID {asset_id} has been deleted successfully."}
            
    raise HTTPException(status_code=404, detail="Asset not found")


@app.get("/allocations", response_model=list[AllocationOut])
def get_allocations():
    return allocations


@app.post("/allocations", response_model=AllocationOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_allocation(alloc_data: AllocationCreate):
    if not re.match(EMAIL_REGEX, alloc_data.employee_email):
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid email format: '{alloc_data.employee_email}'."
        )

    target_asset = None
    for a in assets:
        if a["id"] == alloc_data.asset_id:
            target_asset = a
            break

    if not target_asset:
        raise HTTPException(status_code=400, detail="Asset ID does not exist.")

    if target_asset["status"] != "READY":
        raise HTTPException(
            status_code=400, 
            detail=f"Asset status is '{target_asset['status']}'. Allocations can only be processed for 'READY' assets."
        )

    if alloc_data.allocated_quantity > target_asset["stock_available"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Insufficient stock! Requested: {alloc_data.allocated_quantity}, Available: {target_asset['stock_available']}."
        )

    target_asset["stock_available"] -= alloc_data.allocated_quantity
    
    if target_asset["stock_available"] == 0:
        target_asset["status"] = "ALLOCATED"

    new_id = max([al["id"] for al in allocations], default=0) + 1

    new_allocation = {
        "id": new_id,
        "asset_id": alloc_data.asset_id,
        "employee_email": alloc_data.employee_email,
        "allocated_quantity": alloc_data.allocated_quantity,
        "start_date": alloc_data.start_date,
        "duration_months": alloc_data.duration_months
    }
    allocations.append(new_allocation)
    return new_allocation
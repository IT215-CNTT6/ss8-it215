from fastapi import FastAPI, HTTPException, Status as HttpStatus
from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum
from datetime import date


class StatusEnum(str, Enum):
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    SUSPENDED = "SUSPENDED"

class ShiftEnum(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    NIGHT = "NIGHT"

# Model dùng để hiển thị thông tin Carrier ra ngoài
class CarrierOut(BaseModel):
    id: int
    code: str
    name: str
    max_weight_capacity: int
    status: StatusEnum


class CarrierCreateUpdate(BaseModel):
    code: str = Field(..., description="Mã đối tác phải là duy nhất")
    name: str = Field(..., min_length=3, description="Tên không trống, tối thiểu 3 ký tự")
    max_weight_capacity: int = Field(..., gt=0, description="Tải trọng phải lớn hơn 0")
    status: StatusEnum

# Model dùng để hiển thị Shipment
class ShipmentOut(BaseModel):
    id: int
    carrier_id: int
    order_reference: str
    total_weight: int
    dispatch_date: str
    shift: ShiftEnum

# Model dùng để Validate dữ liệu khi tạo Shipment
class ShipmentCreate(BaseModel):
    carrier_id: int
    order_reference: str = Field(..., min_length=1)
    total_weight: int = Field(..., gt=0, description="Khối lượng phải lớn hơn 0")
    dispatch_date: str = Field(..., description="Định dạng YYYY-MM-DD")
    shift: ShiftEnum



app = FastAPI(title="Logistics Management API")

carriers = [
    {"id": 1, "code": "GHN", "name": "Giao Hang Nhanh", "max_weight_capacity": 5000, "status": "ACTIVE"},
    {"id": 2, "code": "GHTK", "name": "Giao Hang Tiet Kiem", "max_weight_capacity": 3000, "status": "ACTIVE"},
    {"id": 3, "code": "VTP", "name": "Viettel Post", "max_weight_capacity": 10000, "status": "SUSPENDED"}
]

shipments = [
    {
        "id": 1,
        "carrier_id": 1,
        "order_reference": "ORD-2026-001",
        "total_weight": 4200,
        "dispatch_date": "2026-07-01",
        "shift": "MORNING"
    }
]



@app.get("/carriers", response_model=list[CarrierOut])
def get_carriers(
    keyword: Optional[str] = None, 
    status: Optional[StatusEnum] = None, 
    min_weight: Optional[int] = None
):
    filtered_carriers = carriers
    

    if keyword:
        keyword_lower = keyword.lower()
        filtered_carriers = [
            c for c in filtered_carriers 
            if keyword_lower in c["name"].lower() or keyword_lower in c["code"].lower()
        ]
        
    if status:
        filtered_carriers = [c for c in filtered_carriers if c["status"] == status.value]
        
    if min_weight is not None:
        filtered_carriers = [c for c in filtered_carriers if c["max_weight_capacity"] >= min_weight]
        
    return filtered_carriers


@app.get("/carriers/{carrier_id}", response_model=CarrierOut)
def get_carrier(carrier_id: int):
    for carrier in carriers:
        if carrier["id"] == carrier_id:
            return carrier
    raise HTTPException(status_code=404, detail="Carrier not found")


@app.post("/carriers", response_model=CarrierOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_carrier(carrier_data: CarrierCreateUpdate):
    # Quy tắc: Kiểm tra trùng mã code
    for c in carriers:
        if c["code"].upper() == carrier_data.code.upper():
            raise HTTPException(status_code=400, detail=f"Carrier code '{carrier_data.code}' already exists.")
            
    new_id = max([c["id"] for c in carriers], default=0) + 1
    
    new_carrier = {
        "id": new_id,
        "code": carrier_data.code.upper(),
        "name": carrier_data.name,
        "max_weight_capacity": carrier_data.max_weight_capacity,
        "status": carrier_data.status.value
    }
    carriers.append(new_carrier)
    return new_carrier


@app.put("/carriers/{carrier_id}", response_model=CarrierOut)
def update_carrier(carrier_id: int, carrier_data: CarrierCreateUpdate):
    target_carrier = None
    for c in carriers:
        if c["id"] == carrier_id:
            target_carrier = c
            break
            
    if not target_carrier:
        raise HTTPException(status_code=404, detail="Carrier not found")
        

    for c in carriers:
        if c["id"] != carrier_id and c["code"].upper() == carrier_data.code.upper():
            raise HTTPException(status_code=400, detail=f"Carrier code '{carrier_data.code}' already exists.")
            
    # Tiến hành cập nhật dữ liệu
    target_carrier["code"] = carrier_data.code.upper()
    target_carrier["name"] = carrier_data.name
    target_carrier["max_weight_capacity"] = carrier_data.max_weight_capacity
    target_carrier["status"] = carrier_data.status.value
    
    return target_carrier


@app.delete("/carriers/{carrier_id}")
def delete_carrier(carrier_id: int):
    global carriers
    for i, c in enumerate(carriers):
        if c["id"] == carrier_id:
            carriers.pop(i)
            return {"message": f"Carrier with ID {carrier_id} has been deleted successfully."}
            
    raise HTTPException(status_code=404, detail="Carrier not found")




@app.get("/shipments", response_model=list[ShipmentOut])
def get_shipments():
    return shipments


@app.post("/shipments", response_model=ShipmentOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_shipment(shipment_data: ShipmentCreate):

    target_carrier = None
    for c in carriers:
        if c["id"] == shipment_data.carrier_id:
            target_carrier = c
            break
            
    if not target_carrier:
        raise HTTPException(status_code=400, detail="Carrier ID does not exist.")
        

    if target_carrier["status"] != "ACTIVE":
        raise HTTPException(
            status_code=400, 
            detail=f"Selected carrier is currently {target_carrier['status']}. Only ACTIVE carriers can accept shipments."
        )
        

    if shipment_data.total_weight > target_carrier["max_weight_capacity"]:
        raise HTTPException(
            status_code=400, 
            detail=f"Overweight! Shipment weight ({shipment_data.total_weight}) exceeds carrier max capacity ({target_carrier['max_weight_capacity']})."
        )
        

    for s in shipments:
        if (s["carrier_id"] == shipment_data.carrier_id and 
            s["dispatch_date"] == shipment_data.dispatch_date and 
            s["shift"] == shipment_data.shift.value):
            raise HTTPException(
                status_code=400, 
                detail=f"Scheduling conflict! This carrier is already assigned to a shipment on {shipment_data.dispatch_date} during the {shipment_data.shift.value} shift."
            )
            
    # Tự động tăng ID cho shipment
    new_id = max([s["id"] for s in shipments], default=0) + 1
    
    new_shipment = {
        "id": new_id,
        "carrier_id": shipment_data.carrier_id,
        "order_reference": shipment_data.order_reference,
        "total_weight": shipment_data.total_weight,
        "dispatch_date": shipment_data.dispatch_date,
        "shift": shipment_data.shift.value
    }
    shipments.append(new_shipment)
    return new_shipment
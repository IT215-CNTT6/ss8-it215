from fastapi import FastAPI, HTTPException, Status as HttpStatus, Response
from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum

class DeskStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    MAINTENANCE = "MAINTENANCE"

class PaymentStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    CANCELLED = "CANCELLED"

class DeskOut(BaseModel):
    id: int
    desk_number: str
    zone: str
    price_per_day: float
    status: DeskStatus

class DeskCreateUpdate(BaseModel):
    desk_number: str = Field(...)
    zone: str = Field(...)
    price_per_day: float = Field(..., gt=0.0)
    status: DeskStatus

class BookingOut(BaseModel):
    id: int
    desk_id: int
    customer_name: str
    booking_date: str
    payment_status: PaymentStatus

class BookingCreate(BaseModel):
    desk_id: int
    customer_name: str = Field(..., min_length=1)
    booking_date: str = Field(...)
    payment_status: PaymentStatus


app = FastAPI(title="Dedicated Desks Management API")

desks = [
    {"id": 1, "desk_number": "DSK-A-01", "zone": "Zone A - Quiet Space", "price_per_day": 150000.0, "status": "AVAILABLE"},
    {"id": 2, "desk_number": "DSK-B-02", "zone": "Zone B - Creative", "price_per_day": 200000.0, "status": "AVAILABLE"},
    {"id": 3, "desk_number": "DSK-C-03", "zone": "Zone C - Panoramic", "price_per_day": 250000.0, "status": "MAINTENANCE"}
]

bookings = [
    {
        "id": 1,
        "desk_id": 1,
        "customer_name": "Nguyen Van A",
        "booking_date": "2026-07-01",
        "payment_status": "PAID"
    }
]


@app.get("/desks", response_model=list[DeskOut])
def get_desks(
    zone_keyword: Optional[str] = None,
    max_price: Optional[float] = None,
    status: Optional[DeskStatus] = None
):
    filtered_desks = desks

    if zone_keyword:
        zone_keyword_lower = zone_keyword.lower()
        filtered_desks = [d for d in filtered_desks if zone_keyword_lower in d["zone"].lower()]

    if max_price is not None:
        filtered_desks = [d for d in filtered_desks if d["price_per_day"] <= max_price]

    if status:
        filtered_desks = [d for d in filtered_desks if d["status"] == status.value]

    return filtered_desks


@app.get("/desks/{desk_id}", response_model=DeskOut)
def get_desk(desk_id: int):
    for desk in desks:
        if desk["id"] == desk_id:
            return desk
    raise HTTPException(status_code=404, detail="Desk not found")


@app.post("/desks", response_model=DeskOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_desk(desk_data: DeskCreateUpdate):
    for d in desks:
        if d["desk_number"].upper() == desk_data.desk_number.upper():
            raise HTTPException(
                status_code=400,
                detail=f"Desk number '{desk_data.desk_number}' already exists."
            )

    new_id = max([d["id"] for d in desks], default=0) + 1

    new_desk = {
        "id": new_id,
        "desk_number": desk_data.desk_number.upper(),
        "zone": desk_data.zone,
        "price_per_day": desk_data.price_per_day,
        "status": desk_data.status.value
    }
    desks.append(new_desk)
    return new_desk


@app.put("/desks/{desk_id}", response_model=DeskOut)
def update_desk(desk_id: int, desk_data: DeskCreateUpdate):
    target_desk = None
    for d in desks:
        if d["id"] == desk_id:
            target_desk = d
            break

    if not target_desk:
        raise HTTPException(status_code=404, detail="Desk not found")

    for d in desks:
        if d["id"] != desk_id and d["desk_number"].upper() == desk_data.desk_number.upper():
            raise HTTPException(
                status_code=400,
                detail=f"Desk number '{desk_data.desk_number}' already exists in another desk."
            )

    target_desk["desk_number"] = desk_data.desk_number.upper()
    target_desk["zone"] = desk_data.zone
    target_desk["price_per_day"] = desk_data.price_per_day
    target_desk["status"] = desk_data.status.value

    return target_desk


@app.delete("/desks/{desk_id}", status_code=HttpStatus.HTTP_204_NO_CONTENT)
def delete_desk(desk_id: int):
    global desks
    for i, d in enumerate(desks):
        if d["id"] == desk_id:
            desks.pop(i)
            return Response(status_code=HttpStatus.HTTP_204_NO_CONTENT)
            
    raise HTTPException(status_code=404, detail="Desk not found")


@app.get("/bookings", response_model=list[BookingOut])
def get_bookings():
    return bookings


@app.post("/bookings", response_model=BookingOut, status_code=HttpStatus.HTTP_201_CREATED)
def create_booking(booking_data: BookingCreate):
    target_desk = None
    for d in desks:
        if d["id"] == booking_data.desk_id:
            target_desk = d
            break

    if not target_desk:
        raise HTTPException(status_code=400, detail="Desk ID does not exist.")

    if target_desk["status"] != "AVAILABLE":
        raise HTTPException(
            status_code=400,
            detail=f"Desk is currently {target_desk['status']}. Bookings can only be processed for 'AVAILABLE' desks."
        )

    for b in bookings:
        if b["desk_id"] == booking_data.desk_id and b["booking_date"] == booking_data.booking_date:
            raise HTTPException(
                status_code=400,
                detail=f"Overbooking conflict! Desk ID {booking_data.desk_id} is already reserved on {booking_data.booking_date}."
            )

    new_id = max([b["id"] for b in bookings], default=0) + 1

    new_booking = {
        "id": new_id,
        "desk_id": booking_data.desk_id,
        "customer_name": booking_data.customer_name,
        "booking_date": booking_data.booking_date,
        "payment_status": booking_data.payment_status.value
    }
    bookings.append(new_booking)
    return new_booking
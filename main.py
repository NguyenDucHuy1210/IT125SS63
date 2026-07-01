
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from typing import Optional, List
from enum import Enum

app = FastAPI(title="API Quản lý lịch sử dụng phòng học")

class RoomStatus(str, Enum):
    AVAILABLE = "AVAILABLE"
    IN_USE = "IN_USE"
    MAINTENANCE = "MAINTENANCE"


class SlotEnum(str, Enum):
    MORNING = "MORNING"
    AFTERNOON = "AFTERNOON"
    EVENING = "EVENING"


rooms = [
    {"id": 1, "code": "R101", "name": "Room 101", "capacity": 30, "status": RoomStatus.AVAILABLE},
    {"id": 2, "code": "R102", "name": "Room 102", "capacity": 20, "status": RoomStatus.AVAILABLE},
    {"id": 3, "code": "R103", "name": "Room 103", "capacity": 40, "status": RoomStatus.MAINTENANCE}
]

room_bookings = [
    {
        "id": 1,
        "room_id": 1,
        "class_name": "Python Basic",
        "student_count": 25,
        "date": "2026-07-01",
        "slot": SlotEnum.MORNING
    }
]


class RoomCreate(BaseModel):
    code: str = Field(..., min_length=1, description="Mã phòng không được rỗng")
    name: str = Field(..., min_length=1, description="Tên phòng không được rỗng")
    capacity: int = Field(..., gt=0, description="Sức chứa phải lớn hơn 0")
    status: RoomStatus = Field(default=RoomStatus.AVAILABLE)


class RoomUpdate(BaseModel):
    code: Optional[str] = Field(None, min_length=1)
    name: Optional[str] = Field(None, min_length=1)
    capacity: Optional[int] = Field(None, gt=0)
    status: Optional[RoomStatus] = None


class RoomResponse(BaseModel):
    id: int
    code: str
    name: str
    capacity: int
    status: RoomStatus


class BookingCreate(BaseModel):
    room_id: int
    class_name: str = Field(..., min_length=1, description="Tên lớp không được rỗng")
    student_count: int = Field(..., gt=0, description="Số lượng học viên phải lớn hơn 0")
    date: str = Field(..., description="Ngày đặt phòng (Định dạng YYYY-MM-DD)")
    slot: SlotEnum


class BookingResponse(BaseModel):
    id: int
    room_id: int
    class_name: str
    student_count: int
    date: str
    slot: SlotEnum


@app.post("/rooms", response_model=RoomResponse, status_code=201)
def create_room(room_in: RoomCreate):
    for room in rooms:
        if room["code"].upper() == room_in.code.upper():
            raise HTTPException(status_code=400, detail="Mã phòng học (code) đã tồn tại")

    new_id = max([r["id"] for r in rooms]) + 1 if rooms else 1
    new_room = {
        "id": new_id,
        "code": room_in.code,
        "name": room_in.name,
        "capacity": room_in.capacity,
        "status": room_in.status
    }
    rooms.append(new_room)
    return new_room


@app.get("/rooms", response_model=List[RoomResponse])
def get_rooms(
    keyword: Optional[str] = Query(None, description="Tìm theo code hoặc name"),
    status: Optional[RoomStatus] = Query(None, description="Lọc theo trạng thái phòng"),
    min_capacity: Optional[int] = Query(None, gt=0, description="Sức chứa tối thiểu từ mức này trở lên")
):
    filtered_rooms = rooms

    if keyword:
        k_lower = keyword.lower()
        filtered_rooms = [
            r for r in filtered_rooms
            if k_lower in r["code"].lower() or k_lower in r["name"].lower()
        ]

    if status:
        filtered_rooms = [r for r in filtered_rooms if r["status"] == status]

    if min_capacity is not None:
        filtered_rooms = [r for r in filtered_rooms if r["capacity"] >= min_capacity]

    return filtered_rooms


@app.get("/rooms/{room_id}", response_model=RoomResponse)
def get_room_by_id(room_id: int):
    for room in rooms:
        if room["id"] == room_id:
            return room
    raise HTTPException(status_code=404, detail="Room not found")


@app.put("/rooms/{room_id}", response_model=RoomResponse)
def update_room(room_id: int, room_in: RoomUpdate):
    target_room = None
    for room in rooms:
        if room["id"] == room_id:
            target_room = room
            break

    if not target_room:
        raise HTTPException(status_code=404, detail="Room not found")

    if room_in.code and room_in.code.upper() != target_room["code"].upper():
        for room in rooms:
            if room["code"].upper() == room_in.code.upper():
                raise HTTPException(status_code=400, detail="Mã phòng học (code) đã bị trùng")

    if room_in.code is not None:
        target_room["code"] = room_in.code
    if room_in.name is not None:
        target_room["name"] = room_in.name
    if room_in.capacity is not None:
        target_room["capacity"] = room_in.capacity
    if room_in.status is not None:
        target_room["status"] = room_in.status

    return target_room


@app.delete("/rooms/{room_id}")
def delete_room(room_id: int):
    for index, room in enumerate(rooms):
        if room["id"] == room_id:
            rooms.pop(index)
            return {"message": f"Xóa thành công phòng học có ID {room_id}"}
    raise HTTPException(status_code=404, detail="Room not found")


@app.post("/room-bookings", response_model=BookingResponse, status_code=201)
def create_booking(booking_in: BookingCreate):
    target_room = None
    for room in rooms:
        if room["id"] == booking_in.room_id:
            target_room = room
            break

    if not target_room:
        raise HTTPException(status_code=404, detail="Phòng học không tồn tại (room_id không hợp lệ)")

    if target_room["status"] != RoomStatus.AVAILABLE:
        raise HTTPException(
            status_code=400,
            detail=f"Phòng học đang ở trạng thái {target_room['status']}, không thể đặt lịch!"
        )

    if booking_in.student_count > target_room["capacity"]:
        raise HTTPException(
            status_code=400,
            detail=f"Số học viên ({booking_in.student_count}) vượt quá sức chứa tối đa của phòng ({target_room['capacity']})"
        )

    for booking in room_bookings:
        if (
            booking["room_id"] == booking_in.room_id
            and booking["date"] == booking_in.date
            and booking["slot"] == booking_in.slot
        ):
            raise HTTPException(
                status_code=400,
                detail="Phòng này đã có lớp đặt vào ngày và ca học được chọn"
            )

    new_id = max([b["id"] for b in room_bookings]) + 1 if room_bookings else 1
    new_booking = {
        "id": new_id,
        "room_id": booking_in.room_id,
        "class_name": booking_in.class_name,
        "student_count": booking_in.student_count,
        "date": booking_in.date,
        "slot": booking_in.slot
    }
    room_bookings.append(new_booking)
    return new_booking


@app.get("/room-bookings", response_model=List[BookingResponse])
def get_room_bookings():
    return room_bookings
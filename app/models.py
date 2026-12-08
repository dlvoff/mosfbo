from sqlalchemy import Column, Integer, BigInteger, String, ForeignKey, DateTime, Boolean, func
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    tg_id = Column(BigInteger, unique=True, index=True, nullable=False)
    username = Column(String, nullable=True)
    role = Column(String, default="client", index=True)  # pending, client, loader, driver, admin
    company_name = Column(String, nullable=True)
    lang = Column(String, default="ru")  # ru, zh, en

    orders = relationship("Order", back_populates="client")


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(Integer, ForeignKey("users.id"), index=True)
    # Статусы:
    # NEW -> WAIT_ADMIN_CHECK -> READY_FOR_PACKING -> WAIT_PACKING_APPROVAL -> DISPATCHED -> IN_TRANSIT -> WAIT_DELIVERY_APPROVAL -> DELIVERED (или REJECTED)
    status = Column(String, default="NEW", index=True)
    warehouse = Column(String, nullable=True)
    timeslot = Column(String, nullable=True)
    excel_path = Column(String, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

    client = relationship("User", back_populates="orders")
    parcels = relationship("Parcel", back_populates="order", cascade="all, delete-orphan")
    media = relationship("Media", back_populates="order", cascade="all, delete-orphan")
    pdf_files = relationship("OrderPdf", back_populates="order", cascade="all, delete-orphan")


class OrderPdf(Base):
    __tablename__ = "order_pdfs"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), index=True)
    supply_id = Column(String, index=True, nullable=True)
    file_path = Column(String, nullable=False)

    order = relationship("Order", back_populates="pdf_files")


class Parcel(Base):
    __tablename__ = "parcels"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), index=True)
    supply_id = Column(String, index=True, nullable=True)
    box_barcode = Column(String, index=True, nullable=False)
    sku = Column(String, nullable=True)
    quantity = Column(Integer, default=1)
    status = Column(String, default="PENDING")
    is_packed = Column(Boolean, default=False)

    order = relationship("Order", back_populates="parcels")


class Media(Base):
    __tablename__ = "media"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), index=True)
    uploaded_by = Column(Integer, ForeignKey("users.id"))
    file_path = Column(String, nullable=False)
    media_type = Column(String, index=True)  # packing_photo, delivery_photo

    order = relationship("Order", back_populates="media")


class InviteCode(Base):
    __tablename__ = "invite_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String, unique=True, index=True, nullable=False)
    role = Column(String, nullable=False)  # Роль, которая присвоится при активации
    is_used = Column(Boolean, default=False, index=True)
    used_by_tg_id = Column(BigInteger, nullable=True)
    created_at = Column(DateTime, server_default=func.now())

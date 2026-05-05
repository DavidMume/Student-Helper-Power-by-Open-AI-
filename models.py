from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime, timezone

from database import Base


class Student(Base):
    __tablename__ = "students"

    id          = Column(Integer, primary_key=True, index=True)
    microsoft_id = Column(String, unique=True, index=True, nullable=False)
    name        = Column(String, nullable=False)
    email       = Column(String, nullable=False)
    created_at  = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    chat_logs = relationship(
        "ChatLog", back_populates="student", order_by="ChatLog.timestamp"
    )


class ChatLog(Base):
    __tablename__ = "chat_logs"

    id         = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False)
    role       = Column(String, nullable=False)    # "user" or "assistant"
    message    = Column(Text, nullable=False)
    timestamp  = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    tokens_used = Column(Integer, nullable=True)
    session_id  = Column(String, nullable=True)    # UUID per login session

    student = relationship("Student", back_populates="chat_logs")

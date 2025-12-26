# backend/auth/models.py
from datetime import datetime
from enum import Enum
from sqlalchemy import Column, Integer, String, DateTime, Enum as SAEnum
from backend.database import Base

class ClassEnum(str, Enum):
    class_1 = "Class 1"
    class_2 = "Class 2"
    class_3 = "Class 3"
    class_4 = "Class 4"
    class_5 = "Class 5"
    class_6 = "Class 6"
    class_7 = "Class 7"
    class_8 = "Class 8"
    class_9 = "Class 9"
    class_10 = "Class 10"
    class_11 = "Class 11"
    class_12 = "Class 12"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    # "class" is reserved in Python; use "clazz"
    clazz = Column(SAEnum(ClassEnum), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

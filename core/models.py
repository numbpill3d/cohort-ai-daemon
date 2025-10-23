from sqlalchemy import Column, Integer, String, JSON, DateTime, func
from sqlalchemy.ext.asyncio import AsyncAttrs
from datetime import datetime

class Base(AsyncAttrs):
    pass

class User(Base):
    __tablename__ = 'users'
    
    user_id = Column(Integer, primary_key=True, index=True)
    telegram_id = Column(String, unique=True, index=True)
    preferences = Column(JSON)
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())

class Conversation(Base):
    __tablename__ = 'conversations'
    
    conversation_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    message = Column(String)
    response = Column(String)
    timestamp = Column(DateTime, server_default=func.now())
    metadata = Column(JSON)

class Memory(Base):
    __tablename__ = 'memories'
    
    memory_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, index=True)
    memory_type = Column(String)
    content = Column(String)
    summary = Column(String)
    importance_score = Column(Integer)
    created_at = Column(DateTime, server_default=func.now())
    compressed_at = Column(DateTime)

class Event(Base):
    __tablename__ = 'events'
    
    event_id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String)
    description = Column(String)
    timestamp = Column(DateTime, server_default=func.now())
    metadata = Column(JSON)
from sqlalchemy import create_async_engine, Column, Integer, String, JSON, DateTime, func, Index
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from core.models import Base

# Database configuration
DATABASE_URL = "sqlite+aiosqlite:///./database.db"

# Create async engine
engine = create_async_engine(DATABASE_URL, echo=True)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# Initialize database tables
async def initialize_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    # Add indexes
    async with AsyncSessionLocal() as session:
        # User index
        await session.execute(Index('idx_user_id', Base.models.User.telegram_id))
        await session.commit()
        
        # Conversation index
        await session.execute(Index('idx_conversation_ts', Base.models.Conversation.timestamp))
        await session.commit()
        
        # Memory index
        await session.execute(Index('idx_memory_ts', Base.models.Memory.created_at))
        await session.commit()
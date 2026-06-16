from sqlalchemy import create_engine, Column, BigInteger, Numeric, String, DateTime, Index, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.dialects.postgresql import insert
import config

Base = declarative_base()

class ForexOHLCV(Base):
    __tablename__ = 'forex_ohlcv'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    pair = Column(String(10), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    open = Column(Numeric(10, 5))
    high = Column(Numeric(10, 5))
    low = Column(Numeric(10, 5))
    close = Column(Numeric(10, 5))
    volume = Column(BigInteger)

    __table_args__ = (
        UniqueConstraint('pair', 'timestamp', name='uix_pair_timestamp'),
        Index('idx_forex_pair_ts', 'pair', 'timestamp'),
    )

engine = create_engine(config.DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def init_db():
    Base.metadata.create_all(bind=engine)

def bulk_upsert(session, data):
    if not data:
        return
    
    stmt = insert(ForexOHLCV).values(data)
    stmt = stmt.on_conflict_do_nothing(index_elements=['pair', 'timestamp'])
    session.execute(stmt)
    session.commit()

def has_data(pair, year, month=None):
    """Checks if the database already has records for a given pair and time period."""
    session = SessionLocal()
    try:
        from sqlalchemy import and_, extract
        filters = [ForexOHLCV.pair == pair.upper(), extract('year', ForexOHLCV.timestamp) == year]
        if month:
            filters.append(extract('month', ForexOHLCV.timestamp) == month)
        
        # We just need to know if at least ONE record exists for this period
        exists = session.query(ForexOHLCV.id).filter(and_(*filters)).first()
        return exists is not None
    finally:
        session.close()

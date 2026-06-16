from sqlalchemy import Column, Integer, String, DateTime, Numeric, BigInteger, ForeignKey, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship

Base = declarative_base()

class CurrencyPair(Base):
    __tablename__ = 'currency_pairs'
    
    id = Column(Integer, primary_key=True)
    symbol = Column(String(20), unique=True, nullable=False)
    
    bars = relationship("OHLCVBar", back_populates="pair")

class OHLCVBar(Base):
    __tablename__ = 'ohlcv_bars'
    
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    pair_id = Column(Integer, ForeignKey('currency_pairs.id'), nullable=False)
    timeframe = Column(String(10), nullable=False)
    timestamp = Column(DateTime(timezone=True), nullable=False)
    open = Column(Numeric(14, 6), nullable=False)
    high = Column(Numeric(14, 6), nullable=False)
    low = Column(Numeric(14, 6), nullable=False)
    close = Column(Numeric(14, 6), nullable=False)
    volume = Column(BigInteger)
    spread_pips = Column(Numeric(10, 2))

    pair = relationship("CurrencyPair", back_populates="bars")

    __table_args__ = (
        UniqueConstraint('pair_id', 'timeframe', 'timestamp', name='_pair_tf_ts_uc'),
    )

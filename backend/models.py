import datetime
import uuid
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


def gen_node_id():
    return str(uuid.uuid4())


class LegalNode(Base):
    __tablename__ = "legal_nodes"

    id = Column(Integer, primary_key=True, index=True)
    node_id = Column(String(128), unique=True, nullable=False, default=gen_node_id)
    node_type = Column(String(32), nullable=False)
    title = Column(String(256), nullable=True)
    text = Column(Text, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow)
    is_good_law = Column(Boolean, default=True)
    is_latest = Column(Boolean, default=True)
    parent_id = Column(Integer, ForeignKey("legal_nodes.id"), nullable=True)
    parent = relationship("LegalNode", remote_side=[id], backref="children")
    source_reference = Column(String(256), nullable=True)

    citations_from = relationship(
        "Citation",
        foreign_keys="Citation.from_node_id",
        back_populates="from_node",
        cascade="all, delete-orphan",
    )
    citations_to = relationship(
        "Citation",
        foreign_keys="Citation.to_node_id",
        back_populates="to_node",
        cascade="all, delete-orphan",
    )


class Citation(Base):
    __tablename__ = "citations"

    id = Column(Integer, primary_key=True, index=True)
    from_node_id = Column(Integer, ForeignKey("legal_nodes.id"), nullable=False)
    to_node_id = Column(Integer, ForeignKey("legal_nodes.id"), nullable=False)
    relation = Column(String(64), default="CITES")

    from_node = relationship("LegalNode", foreign_keys=[from_node_id], back_populates="citations_from")
    to_node = relationship("LegalNode", foreign_keys=[to_node_id], back_populates="citations_to")


from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Text,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.app.database.connection import Base


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(
        String(100),
        unique=True,
        index=True,
        nullable=False
    )
    filename = Column(String(255), nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    versions = relationship(
        "DatasetVersion",
        back_populates="dataset",
        cascade="all, delete-orphan"
    )

    events = relationship(
        "ProvenanceEvent",
        back_populates="dataset",
        cascade="all, delete-orphan"
    )


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"

    __table_args__ = (
        UniqueConstraint(
            "dataset_id",
            "version_number",
            name="uq_dataset_version"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(
        String(100),
        ForeignKey("datasets.dataset_id"),
        nullable=False
    )
    version_number = Column(Integer, nullable=False)
    file_hash = Column(String(64), nullable=False)
    hash_algorithm = Column(String(20), default="SHA-256")
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    dataset = relationship(
        "Dataset",
        back_populates="versions"
    )


class ProvenanceEvent(Base):
    __tablename__ = "provenance_events"

    id = Column(Integer, primary_key=True, index=True)
    dataset_id = Column(
        String(100),
        ForeignKey("datasets.dataset_id"),
        nullable=False
    )
    version_id = Column(
        Integer,
        ForeignKey("dataset_versions.id"),
        nullable=True
    )
    event_type = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    timestamp = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    dataset = relationship(
        "Dataset",
        back_populates="events"
    )


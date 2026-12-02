"""
SQLAlchemy ORM models for CarbonWise AI.
"""
import json
from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, Text, ForeignKey
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Assessment(Base):
    __tablename__ = "assessments"

    id = Column(String, primary_key=True)
    type = Column(String, nullable=False)         # "household" | "sme"
    status = Column(String, default="pending")    # "pending" | "running" | "completed" | "failed"
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    input_data_json = Column(Text, default="{}")
    result_json = Column(Text, default="{}")

    emission_records = relationship("EmissionRecord", back_populates="assessment", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="assessment", cascade="all, delete-orphan")

    def set_input_data(self, data: dict):
        self.input_data_json = json.dumps(data)

    def get_input_data(self) -> dict:
        return json.loads(self.input_data_json or "{}")

    def set_result(self, data: dict):
        self.result_json = json.dumps(data)

    def get_result(self) -> dict:
        return json.loads(self.result_json or "{}")


class EmissionRecord(Base):
    __tablename__ = "emission_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assessment_id = Column(String, ForeignKey("assessments.id"), nullable=False)
    category = Column(String, nullable=False)
    activity_type = Column(String)
    emissions_kg = Column(Float, default=0.0)
    factor_source = Column(String)

    assessment = relationship("Assessment", back_populates="emission_records")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    assessment_id = Column(String, ForeignKey("assessments.id"), nullable=False)
    rec_id = Column(String)
    title = Column(String)
    category = Column(String)
    priority = Column(String)
    verification_status = Column(String, default="UNVERIFIED")

    assessment = relationship("Assessment", back_populates="recommendations")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    dataset_name = Column(String)
    run_type = Column(String, default="LOCAL_EVALUATION")  # "LOCAL_EVALUATION" | "LANGSMITH"
    scores_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)

    def set_scores(self, scores: dict):
        self.scores_json = json.dumps(scores)

    def get_scores(self) -> dict:
        return json.loads(self.scores_json or "{}")

"""
Module 1 — Task Intake Engine.
Import daily tasks from cron reports (Excel/CSV), normalize, deduplicate, source tagging.
"""
from app.intake.service import IntakeService
from app.intake.repository import TaskIntakeRepository

__all__ = ["IntakeService", "TaskIntakeRepository"]

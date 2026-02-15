"""
Lexvia Operations & Productivity — modular workflow platform.
Single source of truth; no spreadsheet chaining.

core/     → app.core
modules/  → intake, pipeline, execution, reporting, hr, billing
database/ → app.database
api/       → app.api
"""
from app.modules.intake import IntakeService
from app.modules.pipeline import PipelineService
from app.modules.execution import ExecutionService
from app.modules.reporting import ReportingService
from app.modules.hr import HRDashboardService
from app.modules.billing import BillingService

__all__ = [
    "IntakeService",
    "PipelineService",
    "ExecutionService",
    "ReportingService",
    "HRDashboardService",
    "BillingService",
]

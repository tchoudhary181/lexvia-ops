"""
Module 7 — HR Productivity Engine.
Compute analyst productivity: TaskCount × APT = Minutes; Utilization = Minutes ÷ AvailableMinutes.
Outputs: HRDashboard.csv and dashboard-ready data.
"""
from app.hr.service import HRDashboardService

__all__ = ["HRDashboardService"]

"""JSON reports consumed by the web pages."""
from .annual import AnnualReport
from .base import Market, Report, TargetData
from .comparison import ComparisonReport
from .long_run import LongRunReport
from .signal import DcaLiveTradesReport, HistoryReport, MainLiveTradesReport, StatusReport

ALL_REPORTS: tuple[Report, ...] = (
    StatusReport(), MainLiveTradesReport(), DcaLiveTradesReport(), HistoryReport(),
    AnnualReport(), ComparisonReport(), LongRunReport(),
)

__all__ = ["ALL_REPORTS", "Market", "Report", "TargetData"]

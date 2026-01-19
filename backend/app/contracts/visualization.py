"""
Visualization contract schemas.
"""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field

from app.contracts.analysis import ResultAnalysisOutput
from app.contracts.execution import QueryExecutionOutput
from app.contracts.intent import QueryIntentOutput


class ChartType(str, Enum):
    """Supported chart types."""

    BAR = "bar"
    LINE = "line"
    PIE = "pie"
    SCATTER = "scatter"
    TABLE = "table"
    AREA = "area"
    HISTOGRAM = "histogram"
    HEATMAP = "heatmap"
    DONUT = "donut"
    STACKED_BAR = "stacked_bar"
    GROUPED_BAR = "grouped_bar"
    NONE = "none"  # No visualization appropriate


class AxisType(str, Enum):
    """Data type for axis encoding."""

    QUANTITATIVE = "quantitative"  # Numeric values
    TEMPORAL = "temporal"  # Date/time values
    NOMINAL = "nominal"  # Categorical (unordered)
    ORDINAL = "ordinal"  # Categorical (ordered)


class AxisConfig(BaseModel):
    """Configuration for a chart axis."""

    field: str  # Column name
    title: str  # Display title
    data_type: AxisType
    format: Optional[str] = None  # Number/date format
    sort: Optional[str] = None  # "ascending", "descending", None


class ChartRecommendation(BaseModel):
    """A chart type recommendation."""

    chart_type: ChartType
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str


class VisualizationInput(BaseModel):
    """Input for visualization agent."""

    user_query: str
    intent: QueryIntentOutput
    query_results: QueryExecutionOutput
    analysis: Optional[ResultAnalysisOutput] = None  # May be None if analysis failed


class VisualizationOutput(BaseModel):
    """Output from visualization agent."""

    recommended_chart: ChartRecommendation
    alternatives: list[ChartRecommendation] = Field(default_factory=list)
    vega_lite_spec: Optional[dict[str, Any]] = None  # Full Vega-Lite JSON spec
    chart_title: str = ""
    chart_description: str = ""
    x_axis: Optional[AxisConfig] = None
    y_axis: Optional[AxisConfig] = None
    color_field: Optional[str] = None
    size_field: Optional[str] = None
    data_for_chart: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)

    def has_visualization(self) -> bool:
        """Check if a visualization was generated."""
        return self.recommended_chart.chart_type != ChartType.NONE

    def get_vega_lite_json(self) -> Optional[str]:
        """Get the Vega-Lite spec as a JSON string."""
        if not self.vega_lite_spec:
            return None
        import json
        return json.dumps(self.vega_lite_spec, indent=2)

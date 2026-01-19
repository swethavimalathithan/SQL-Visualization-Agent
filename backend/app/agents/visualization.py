"""
Visualization Agent - Recommends and generates chart configurations.
"""

from typing import Any, Type

from pydantic import BaseModel, Field

from app.agents.base import LLMAgent
from app.contracts.visualization import (
    AxisConfig,
    AxisType,
    ChartRecommendation,
    ChartType,
    VisualizationInput,
    VisualizationOutput,
)
from app.llm.gemini import GeminiClient
from app.llm.prompts import VISUALIZATION_PROMPT, VISUALIZATION_SYSTEM_INSTRUCTION


class VizLLMResponse(BaseModel):
    """LLM response format for visualization recommendation."""

    chart_type: str = Field(description="Recommended chart type")
    confidence: float = Field(ge=0.0, le=1.0)
    reasoning: str = Field(description="Why this chart type was chosen")
    x_field: str | None = None
    x_title: str | None = None
    x_type: str | None = None
    y_field: str | None = None
    y_title: str | None = None
    y_type: str | None = None
    color_field: str | None = None
    chart_title: str = ""
    chart_description: str = ""
    alternatives: list[dict] = Field(default_factory=list)


class VisualizationAgent(LLMAgent[VisualizationInput, VisualizationOutput]):
    """
    Agent responsible for visualization recommendations.

    Provides:
    - Chart type recommendations
    - Axis configurations
    - Vega-Lite specifications
    - Alternative visualizations
    """

    def __init__(self, llm_client: GeminiClient):
        super().__init__("visualization", llm_client)

    @property
    def input_schema(self) -> Type[VisualizationInput]:
        return VisualizationInput

    @property
    def output_schema(self) -> Type[VisualizationOutput]:
        return VisualizationOutput

    async def _execute(self, input_data: VisualizationInput) -> VisualizationOutput:
        """Generate visualization recommendation."""

        # Check if visualization is appropriate
        if input_data.query_results.is_empty():
            return self._no_visualization("No data to visualize")

        if input_data.query_results.row_count == 1 and len(input_data.query_results.columns) <= 2:
            return self._table_only("Single row result - displayed as table")

        # Get column types for context
        column_types = ", ".join(
            f"{c.name} ({c.data_type})" for c in input_data.query_results.columns
        )

        # Format insights (handle None analysis)
        insights_str = ""
        if input_data.analysis and input_data.analysis.insights:
            insights_str = "\n".join(
                f"- {i.title}: {i.description}"
                for i in input_data.analysis.insights[:5]
            )

        prompt = VISUALIZATION_PROMPT.format(
            user_query=input_data.user_query,
            row_count=input_data.query_results.row_count,
            column_types=column_types,
            intent_type=input_data.intent.intent_type.value,
            insights=insights_str or "No specific insights",
        )

        response = await self._generate_structured(
            prompt=prompt,
            response_model=VizLLMResponse,
            system_instruction=VISUALIZATION_SYSTEM_INSTRUCTION,
            temperature=0.3,
        )

        return self._convert_response(response, input_data)

    def _no_visualization(self, reason: str) -> VisualizationOutput:
        """Return output indicating no visualization."""
        return VisualizationOutput(
            recommended_chart=ChartRecommendation(
                chart_type=ChartType.NONE,
                confidence=1.0,
                reasoning=reason,
            ),
            chart_title="",
            chart_description=reason,
            data_for_chart=[],
        )

    def _table_only(self, reason: str) -> VisualizationOutput:
        """Return output recommending table display."""
        return VisualizationOutput(
            recommended_chart=ChartRecommendation(
                chart_type=ChartType.TABLE,
                confidence=1.0,
                reasoning=reason,
            ),
            chart_title="Query Results",
            chart_description=reason,
            data_for_chart=[],
        )

    def _convert_response(
        self, response: VizLLMResponse, input_data: VisualizationInput
    ) -> VisualizationOutput:
        """Convert LLM response to output format."""

        # Map chart type
        chart_map = {
            "bar": ChartType.BAR,
            "line": ChartType.LINE,
            "pie": ChartType.PIE,
            "scatter": ChartType.SCATTER,
            "table": ChartType.TABLE,
            "area": ChartType.AREA,
            "histogram": ChartType.HISTOGRAM,
            "heatmap": ChartType.HEATMAP,
            "donut": ChartType.DONUT,
            "stacked_bar": ChartType.STACKED_BAR,
            "grouped_bar": ChartType.GROUPED_BAR,
            "none": ChartType.NONE,
        }

        chart_type = chart_map.get(response.chart_type.lower(), ChartType.TABLE)

        # Map axis types
        axis_type_map = {
            "quantitative": AxisType.QUANTITATIVE,
            "temporal": AxisType.TEMPORAL,
            "nominal": AxisType.NOMINAL,
            "ordinal": AxisType.ORDINAL,
        }

        # Build axis configs
        x_axis = None
        if response.x_field:
            x_axis = AxisConfig(
                field=response.x_field,
                title=response.x_title or response.x_field,
                data_type=axis_type_map.get(
                    (response.x_type or "nominal").lower(),
                    AxisType.NOMINAL,
                ),
            )

        y_axis = None
        if response.y_field:
            y_axis = AxisConfig(
                field=response.y_field,
                title=response.y_title or response.y_field,
                data_type=axis_type_map.get(
                    (response.y_type or "quantitative").lower(),
                    AxisType.QUANTITATIVE,
                ),
            )

        # Build alternatives
        alternatives = []
        for alt in response.alternatives:
            alt_type = chart_map.get(alt.get("chart_type", "table").lower(), ChartType.TABLE)
            alternatives.append(ChartRecommendation(
                chart_type=alt_type,
                confidence=alt.get("confidence", 0.5),
                reasoning=alt.get("reasoning", ""),
            ))

        # Generate Vega-Lite spec
        vega_lite_spec = None
        if chart_type != ChartType.NONE and chart_type != ChartType.TABLE:
            vega_lite_spec = self._generate_vega_lite_spec(
                chart_type=chart_type,
                data=input_data.query_results.rows,
                x_axis=x_axis,
                y_axis=y_axis,
                color_field=response.color_field,
                title=response.chart_title,
            )

        return VisualizationOutput(
            recommended_chart=ChartRecommendation(
                chart_type=chart_type,
                confidence=response.confidence,
                reasoning=response.reasoning,
            ),
            alternatives=alternatives,
            vega_lite_spec=vega_lite_spec,
            chart_title=response.chart_title,
            chart_description=response.chart_description,
            x_axis=x_axis,
            y_axis=y_axis,
            color_field=response.color_field,
            data_for_chart=input_data.query_results.rows[:1000],  # Limit data
        )

    def _generate_vega_lite_spec(
        self,
        chart_type: ChartType,
        data: list[dict],
        x_axis: AxisConfig | None,
        y_axis: AxisConfig | None,
        color_field: str | None,
        title: str,
    ) -> dict[str, Any]:
        """Generate Vega-Lite specification."""

        # Ensure data is not empty
        if not data:
            return None

        # Clean data - convert any non-serializable values to strings
        clean_data = []
        for row in data[:500]:  # Limit data points
            clean_row = {}
            for k, v in row.items():
                if v is None:
                    clean_row[k] = None
                elif isinstance(v, (int, float, str, bool)):
                    clean_row[k] = v
                else:
                    clean_row[k] = str(v)
            clean_data.append(clean_row)

        spec: dict[str, Any] = {
            "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
            "title": title or "Chart",
            "data": {"values": clean_data},
            "autosize": {"type": "fit", "contains": "padding"},
        }

        # Map chart types to Vega-Lite marks
        mark_map = {
            ChartType.BAR: "bar",
            ChartType.LINE: "line",
            ChartType.PIE: "arc",
            ChartType.SCATTER: "point",
            ChartType.AREA: "area",
            ChartType.HISTOGRAM: "bar",
            ChartType.DONUT: "arc",
            ChartType.STACKED_BAR: "bar",
            ChartType.GROUPED_BAR: "bar",
        }

        spec["mark"] = {"type": mark_map.get(chart_type, "bar"), "tooltip": True}

        # Build encoding
        encoding: dict[str, Any] = {}

        # Special handling for pie/donut charts - completely different encoding
        if chart_type in (ChartType.PIE, ChartType.DONUT):
            # For pie charts: theta = value (quantitative), color = category (nominal)
            if y_axis:
                encoding["theta"] = {
                    "field": y_axis.field,
                    "type": "quantitative",
                    "stack": True,
                }
            if x_axis:
                encoding["color"] = {
                    "field": x_axis.field,
                    "type": "nominal",
                    "legend": {"title": x_axis.title},
                }
            elif color_field:
                encoding["color"] = {
                    "field": color_field,
                    "type": "nominal",
                }
            if chart_type == ChartType.DONUT:
                spec["mark"]["innerRadius"] = 50
        else:
            # Standard x/y encoding for other chart types
            if x_axis:
                encoding["x"] = {
                    "field": x_axis.field,
                    "type": x_axis.data_type.value,
                    "title": x_axis.title,
                }

            if y_axis:
                encoding["y"] = {
                    "field": y_axis.field,
                    "type": y_axis.data_type.value,
                    "title": y_axis.title,
                }

            if color_field:
                encoding["color"] = {
                    "field": color_field,
                    "type": "nominal",
                }

        # Stacked bar handling
        if chart_type == ChartType.STACKED_BAR and color_field:
            encoding["color"] = {"field": color_field, "type": "nominal"}

        spec["encoding"] = encoding

        return spec

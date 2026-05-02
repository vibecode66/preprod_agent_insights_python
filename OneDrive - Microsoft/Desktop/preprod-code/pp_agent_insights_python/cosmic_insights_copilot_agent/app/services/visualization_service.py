"""
Visualization selection engine & chart generation.
Automatically picks the best chart type and renders it as a base64 PNG.
"""

from __future__ import annotations

import base64
import io
import logging
import re
from typing import Any

import matplotlib
matplotlib.use("Agg")  # headless backend for Azure Functions
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker

logger = logging.getLogger("cosmic_insights.visualization")

# ── Chart type selection heuristics ──────────────────────────────
_TIME_PATTERNS = re.compile(
    r"\b(month|year|date|day|week|quarter|trend|over time|time series|timeline)\b",
    re.IGNORECASE,
)
_DISTRIBUTION_PATTERNS = re.compile(
    r"\b(distribution|proportion|percentage|share|breakdown|split)\b",
    re.IGNORECASE,
)
_RANKING_PATTERNS = re.compile(
    r"\b(top|bottom|rank|highest|lowest|most|least|best|worst)\b",
    re.IGNORECASE,
)


class VisualizationService:

    # ── chart type selection ──────────────────────────────────────
    def select_chart_type(
        self,
        user_question: str,
        columns: list[str],
        data: list[dict[str, Any]],
    ) -> str:
        q = user_question.lower()

        if _TIME_PATTERNS.search(q):
            return "line"
        if _DISTRIBUTION_PATTERNS.search(q):
            if len(data) <= 8:
                return "pie"
            return "bar"
        if _RANKING_PATTERNS.search(q):
            return "bar"

        # Heuristic: if the first column looks like a date → line chart
        if columns and data:
            sample = str(data[0].get(columns[0], ""))
            if re.match(r"\d{4}-\d{2}", sample):
                return "line"

        # Multi-value numeric columns → grouped bar
        numeric_cols = [
            c for c in columns
            if data and isinstance(data[0].get(c), (int, float))
        ]
        if len(numeric_cols) >= 2:
            return "grouped_bar"

        if len(data) <= 6:
            return "pie"

        return "bar"

    # ── chart rendering ───────────────────────────────────────────
    def render_chart(
        self,
        chart_type: str,
        columns: list[str],
        data: list[dict[str, Any]],
        title: str = "Cosmic Insights",
    ) -> str | None:
        """Render chart and return base64-encoded PNG string, or None on failure."""
        if not data or not columns:
            return None

        try:
            fig, ax = plt.subplots(figsize=(10, 5))

            label_col = columns[0]
            value_cols = columns[1:]
            labels = [str(row.get(label_col, "")) for row in data]

            if chart_type == "line":
                self._render_line(ax, labels, value_cols, data)
            elif chart_type == "pie":
                self._render_pie(ax, labels, value_cols, data)
            elif chart_type == "grouped_bar":
                self._render_grouped_bar(ax, labels, value_cols, data)
            else:  # bar (default)
                self._render_bar(ax, labels, value_cols, data)

            if chart_type != "pie":
                ax.set_title(title, fontsize=13, fontweight="bold", pad=12)
                ax.tick_params(axis="x", rotation=45)
                ax.yaxis.set_major_formatter(
                    ticker.FuncFormatter(lambda x, _: f"{x:,.0f}")
                )
            else:
                ax.set_title(title, fontsize=13, fontweight="bold", pad=12)

            fig.tight_layout()

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150)
            plt.close(fig)
            buf.seek(0)
            b64 = base64.b64encode(buf.read()).decode("utf-8")
            logger.info("Chart rendered: type=%s, data_points=%d", chart_type, len(data))
            return b64

        except Exception as exc:
            logger.error("Chart rendering failed: %s", exc)
            plt.close("all")
            return None

    # ── private renderers ─────────────────────────────────────────
    @staticmethod
    def _render_bar(ax, labels, value_cols, data):
        values = [float(data[i].get(value_cols[0], 0) or 0) for i in range(len(data))]
        colors = plt.cm.viridis([i / max(len(labels), 1) for i in range(len(labels))])
        ax.bar(labels, values, color=colors)
        ax.set_ylabel(value_cols[0])

    @staticmethod
    def _render_line(ax, labels, value_cols, data):
        for vc in value_cols:
            values = [float(data[i].get(vc, 0) or 0) for i in range(len(data))]
            ax.plot(labels, values, marker="o", linewidth=2, label=vc)
        if len(value_cols) > 1:
            ax.legend()
        ax.set_ylabel(value_cols[0] if len(value_cols) == 1 else "Value")

    @staticmethod
    def _render_pie(ax, labels, value_cols, data):
        values = [float(data[i].get(value_cols[0], 0) or 0) for i in range(len(data))]
        ax.pie(
            values,
            labels=labels,
            autopct="%1.1f%%",
            startangle=140,
            colors=plt.cm.Set3.colors[: len(labels)],
        )

    @staticmethod
    def _render_grouped_bar(ax, labels, value_cols, data):
        import numpy as np

        x = np.arange(len(labels))
        width = 0.8 / len(value_cols)
        for idx, vc in enumerate(value_cols):
            values = [float(data[i].get(vc, 0) or 0) for i in range(len(data))]
            ax.bar(x + idx * width, values, width, label=vc)
        ax.set_xticks(x + width * (len(value_cols) - 1) / 2)
        ax.set_xticklabels(labels)
        ax.legend()
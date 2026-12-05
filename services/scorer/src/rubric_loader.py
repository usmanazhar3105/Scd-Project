import logging
from pathlib import Path
from typing import Any

import yaml

from src.config import settings

logger = logging.getLogger("rubric_loader")


class RubricLoader:
    def __init__(self) -> None:
        self.rubrics_dir = Path(settings.RUBRICS_DIR)

    def get_rubric(self, dimension: str) -> dict[str, Any]:
        """Load YAML rubric for dimension."""
        file_path = self.rubrics_dir / f"{dimension}.yaml"
        if not file_path.exists():
            raise FileNotFoundError(f"Rubric file not found for dimension '{dimension}' at {file_path}")

        with open(file_path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
            return data or {}

    def format_system_prompt(self, dimension: str) -> tuple[str, str]:
        """
        Format rubric anchors into a system prompt for Claude.
        Returns (system_prompt, rubric_version).
        """
        rubric = self.get_rubric(dimension)
        rubric_name = rubric.get("name", dimension.replace("_", " ").title())
        version = rubric.get("version", "1.0.0")
        description = rubric.get("description", "")

        anchors_block = ""
        anchors = rubric.get("anchors", {})
        for score_val in sorted(anchors.keys(), key=lambda x: int(x)):
            lvl = anchors[score_val]
            score_num = lvl.get("score", score_val)
            label = lvl.get("label", "")
            desc = lvl.get("description", "")
            ex = lvl.get("example", "")
            anchors_block += (
                f"- Score {score_num} ({label}): {desc}\n"
                f"  Example: \"{ex}\"\n"
            )

        system_prompt = (
            f"You are the IdeaValidator M10 Scorer model evaluating the '{dimension}' dimension.\n"
            f"Rubric: {rubric_name} (Version {version})\n"
            f"Description: {description}\n\n"
            f"Anchor Criteria (Scores 0 to 5):\n"
            f"{anchors_block}\n"
            "INSTRUCTIONS:\n"
            "1. Carefully evaluate the idea text and evidence quotes against the anchors.\n"
            "2. Cite matching card/evidence IDs in evidence_ids.\n"
            "3. Assign a score from 0.0 to 5.0 (can be decimal, e.g. 3.5).\n"
            "4. Provide confidence (0.0 to 1.0) and a concise analytical reason.\n"
            "5. Respond with strictly valid JSON only in this exact structure:\n"
            "{\n"
            '  "score": float,\n'
            '  "confidence": float,\n'
            '  "evidence_ids": [string],\n'
            '  "reason": string\n'
            "}"
        )
        return system_prompt, version


rubric_loader = RubricLoader()

"""
Zenith Browser Agent — Plan Gallery
=====================================
Save and retrieve successful task plans.
Inspired by magentic-ui's Plan Learning feature.

When a task completes successfully, the plan is saved.
For future similar tasks, the closest matching plan
is retrieved and used as a starting point.
"""

import json
import time
from pathlib import Path
from typing import Optional, List, Dict
from dataclasses import dataclass, field, asdict

from .config import PLANS_DIR


@dataclass
class SavedPlan:
    """A successfully executed plan stored for reuse."""
    task: str
    plan_text: str
    steps_taken: int
    elapsed_seconds: float
    success: bool
    urls_visited: List[str] = field(default_factory=list)
    queries_used: List[str] = field(default_factory=list)
    findings_count: int = 0
    timestamp: float = field(default_factory=time.time)
    model_used: str = ""
    tags: List[str] = field(default_factory=list)


class PlanGallery:
    """
    Persistence layer for successful task plans.
    Plans are saved as JSON and can be retrieved by similarity.
    """

    def __init__(self, gallery_dir: Optional[Path] = None):
        self.gallery_dir = gallery_dir or PLANS_DIR
        self.gallery_dir.mkdir(parents=True, exist_ok=True)
        self._plans: List[SavedPlan] = []
        self._load_all()

    def _load_all(self):
        """Load all saved plans from disk."""
        self._plans.clear()
        for path in sorted(self.gallery_dir.glob("*.json")):
            try:
                with open(path) as f:
                    data = json.load(f)
                self._plans.append(SavedPlan(**data))
            except Exception as e:
                print(f"⚠️ Error loading plan {path}: {e}")

    def save_plan(self, plan: SavedPlan):
        """Save a plan to disk."""
        # Generate filename from task
        safe_name = "".join(
            c if c.isalnum() or c in " -_" else "_"
            for c in plan.task[:60]
        ).strip().replace(" ", "_")
        filename = f"{int(plan.timestamp)}_{safe_name}.json"
        
        path = self.gallery_dir / filename
        with open(path, "w") as f:
            json.dump(asdict(plan), f, indent=2)
        
        self._plans.append(plan)
        print(f"💾 Plan saved: {filename}")

    def find_similar(self, task: str, top_k: int = 3) -> List[SavedPlan]:
        """
        Find saved plans similar to the given task.
        Uses simple keyword overlap for matching.
        """
        if not self._plans:
            return []

        # Tokenize the query
        task_words = set(task.lower().split())
        
        scored = []
        for plan in self._plans:
            if not plan.success:
                continue
            plan_words = set(plan.task.lower().split())
            # Jaccard similarity
            intersection = len(task_words & plan_words)
            union = len(task_words | plan_words)
            score = intersection / union if union > 0 else 0
            
            # Boost by tag matching
            for tag in plan.tags:
                if tag.lower() in task.lower():
                    score += 0.2
            
            scored.append((score, plan))
        
        scored.sort(key=lambda x: x[0], reverse=True)
        return [plan for score, plan in scored[:top_k] if score > 0.1]

    def get_plan_context(self, task: str) -> str:
        """
        Generate context text about similar past plans
        to inject into model prompts.
        """
        similar = self.find_similar(task)
        if not similar:
            return ""
        
        lines = ["## Similar Past Plans (from Plan Gallery):"]
        for plan in similar:
            lines.append(f"\n### Task: {plan.task}")
            lines.append(f"Result: {'✅ Success' if plan.success else '❌ Failed'}")
            lines.append(f"Steps: {plan.steps_taken}, Time: {plan.elapsed_seconds:.0f}s")
            if plan.queries_used:
                lines.append(f"Queries used: {', '.join(plan.queries_used[:5])}")
            lines.append(f"Plan:\n{plan.plan_text[:500]}")
        
        return "\n".join(lines)

    @property
    def count(self) -> int:
        return len(self._plans)

    @property
    def successful_plans(self) -> List[SavedPlan]:
        return [p for p in self._plans if p.success]

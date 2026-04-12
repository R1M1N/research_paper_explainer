"""
Zenith Browser Agent — Planner Agent
======================================
Decides WHAT to do. Uses Qwen3-VL for strategic reasoning.
Inspired by nanobrowser's Planner/Navigator split.

The Planner:
  1. Takes the task + current screenshot + state memory
  2. Creates a numbered step-by-step plan
  3. Monitors Navigator progress, replanning if stuck
  4. Can switch strategy if current plan isn't working
"""

from typing import Optional, List
from PIL import Image

from ..models.base import BaseModelAdapter
from ..state_memory import StateMemory


class PlannerAgent:
    """
    High-level planner that creates and manages task plans.
    Uses Qwen3-VL for reasoning, but abstracts away model specifics.
    """

    def __init__(self, model: BaseModelAdapter, memory: StateMemory):
        self.model = model
        self.memory = memory
        self._current_plan: Optional[str] = None
        self._plan_step: int = 0
        self._plan_attempts: int = 0
        self._max_replans: int = 3

    def create_plan(
        self,
        task: str,
        current_url: str = "",
        page_title: str = "",
        image: Optional[Image.Image] = None,
    ) -> str:
        """
        Create an initial plan for the task.
        
        Returns:
            Plan text as a numbered list
        """
        context = self.memory.get_context_prompt()
        
        if hasattr(self.model, 'create_plan'):
            plan = self.model.create_plan(
                task=task,
                current_url=current_url,
                page_title=page_title,
                context=context,
                image=image,
            )
        else:
            plan = self.model.get_action(
                image=image or Image.new("RGB", (100, 100)),
                task=f"Create a step-by-step plan for: {task}",
                context=context,
            )
        
        self._current_plan = plan
        self._plan_step = 0
        self._plan_attempts += 1
        self.memory.set_plan(plan)
        
        return plan

    def replan(
        self,
        task: str,
        failure_reason: str,
        current_url: str = "",
        image: Optional[Image.Image] = None,
    ) -> Optional[str]:
        """
        Create a new plan after failure. Returns None if max replans exceeded.
        """
        if self._plan_attempts >= self._max_replans:
            return None

        # Add failure context
        context = self.memory.get_context_prompt()
        context += f"\n\n⚠️ PREVIOUS PLAN FAILED: {failure_reason}"
        context += f"\n⚠️ This is replan attempt {self._plan_attempts + 1}/{self._max_replans}"
        context += "\n⚠️ You MUST try a DIFFERENT approach this time."

        if hasattr(self.model, 'create_plan'):
            plan = self.model.create_plan(
                task=task,
                current_url=current_url,
                page_title="",
                context=context,
                image=image,
            )
        else:
            plan = self.model.get_action(
                image=image or Image.new("RGB", (100, 100)),
                task=f"Create a NEW plan (different from before) for: {task}",
                context=context,
            )

        self._current_plan = plan
        self._plan_step = 0
        self._plan_attempts += 1
        self.memory.set_plan(plan)
        
        return plan

    def get_current_step_instruction(self) -> Optional[str]:
        """Get the current step instruction from the plan."""
        if not self._current_plan:
            return None
        
        lines = self._current_plan.strip().split("\n")
        step_lines = [l for l in lines if l.strip() and l.strip()[0].isdigit()]
        
        if self._plan_step < len(step_lines):
            return step_lines[self._plan_step].strip()
        return None

    def advance_step(self):
        """Move to the next step in the plan."""
        self._plan_step += 1

    @property
    def current_plan(self) -> Optional[str]:
        return self._current_plan

    @property
    def plan_step(self) -> int:
        return self._plan_step

    @property
    def has_more_steps(self) -> bool:
        if not self._current_plan:
            return False
        lines = self._current_plan.strip().split("\n")
        step_lines = [l for l in lines if l.strip() and l.strip()[0].isdigit()]
        return self._plan_step < len(step_lines)

    @property
    def can_replan(self) -> bool:
        return self._plan_attempts < self._max_replans

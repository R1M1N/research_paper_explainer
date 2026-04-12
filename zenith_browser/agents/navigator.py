"""
Zenith Browser Agent — Navigator Agent
========================================
Executes HOW to do things. Uses MAI-UI for precise
browser actions. Works under the Planner's direction.

The Navigator:
  1. Receives an instruction from the Planner
  2. Takes a screenshot of current state
  3. Uses MAI-UI to decide the exact browser action
  4. Executes the action
  5. Reports success/failure back
"""

from typing import Optional, Tuple
from PIL import Image

from ..models.base import BaseModelAdapter
from ..browser import BrowserController
from ..actions import ActionParser, ActionExecutor, ParsedAction, ActionType
from ..loop_detector import LoopDetector, StuckReason
from ..state_memory import StateMemory
from ..screenshot import ScreenshotDiffer, resize_for_vlm


class NavigatorAgent:
    """
    Executes browser actions using a VLM model (MAI-UI).
    Includes loop detection and action validation.
    """

    def __init__(
        self,
        model: BaseModelAdapter,
        browser: BrowserController,
        memory: StateMemory,
        loop_detector: Optional[LoopDetector] = None,
    ):
        self.model = model
        self.browser = browser
        self.memory = memory
        self.loop_detector = loop_detector or LoopDetector()
        self.action_executor = ActionExecutor(browser)
        self.screenshot_differ = ScreenshotDiffer()
        self._action_history_text = ""

    def update_model(self, model: BaseModelAdapter):
        """Update the model used by this navigator."""
        self.model = model

    async def execute_step(
        self,
        task: str,
        plan_instruction: Optional[str] = None,
        dom_context: Optional[str] = None,
    ) -> Tuple[ParsedAction, bool, str]:
        """
        Execute one step of navigation.
        
        Args:
            task: The overall task
            plan_instruction: Specific instruction from Planner
            dom_context: DOM elements text from dom_capture() (optional)
            
        Returns:
            (parsed_action, success, message)
        """
        # 1. Check if stuck
        loop_check = self.loop_detector.check()
        stuck_context = ""
        if loop_check.reason != StuckReason.NOT_STUCK:
            stuck_context = f"\n\n🚨 WARNING: {loop_check.suggestion}"
            
            # If there's a forced action, execute it directly
            if loop_check.force_action:
                print(f"🔄 Loop breaker forcing: {loop_check.force_action}")
                success = await self.action_executor.execute(loop_check.force_action)
                return loop_check.force_action, success, f"Loop breaker: {loop_check.reason.value}"

        # 2. Take screenshot
        image, sc_path = await self.browser.take_screenshot_pil()
        
        # Check screenshot diff
        is_same = self.screenshot_differ.is_same(image)
        if is_same:
            stuck_context += "\n⚠️ Screenshot is IDENTICAL to previous. Your last action had no effect."

        # 3. Build context (includes DOM if available)
        context = self.memory.get_context_prompt()
        context += stuck_context
        
        # Inject DOM elements so the model can reference elements by index
        if dom_context:
            context += f"\n\n{dom_context}\n"
            context += "\nYou can reference elements by their [index] number in your action.\n"
        
        # Add plan instruction if available
        full_task = task
        if plan_instruction:
            full_task = f"Overall task: {task}\nCurrent step: {plan_instruction}"

        # 4. Get action from model
        raw_output = self.model.get_action(
            image=image,
            task=full_task,
            history=self._action_history_text,
            context=context,
        )
        
        print(f"🤖 Navigator: {raw_output[:200]}...")

        # 5. Parse action
        action = ActionParser.parse(raw_output)
        
        if action.action_type == ActionType.UNKNOWN:
            self.memory.record_action("unknown", raw_output[:100], await self.browser.get_url(), False)
            return action, False, "Could not parse model output"

        # 6. Execute action
        # Record pre-action URL
        pre_url = await self.browser.get_url()
        
        success = await self.action_executor.execute(action)
        
        # Record post-action URL
        post_url = await self.browser.get_url()

        # 7. Update state
        action_desc = f"{action.action_type.value}"
        if action.coordinates:
            action_desc += f" at ({action.coordinates[0]:.0f}, {action.coordinates[1]:.0f})"
        if action.text:
            action_desc += f" '{action.text[:30]}'"
        
        self.memory.record_action(action.action_type.value, action_desc, post_url, success)
        self.memory.record_url(post_url)
        self.loop_detector.record_action(action, success)
        self.loop_detector.record_url(post_url)
        
        # Detect search queries
        if action.action_type == ActionType.TYPE and action.text:
            self.memory.record_query(action.text)

        # Update text history
        step = self.memory.step_count
        status = "✅" if success else "❌"
        self._action_history_text += f"Step {step}: {status} {action_desc}\n"
        # Keep history manageable
        history_lines = self._action_history_text.strip().split("\n")
        if len(history_lines) > 10:
            self._action_history_text = "\n".join(history_lines[-10:]) + "\n"

        # 8. Determine message
        msg = f"{action.action_type.value}"
        if action.action_type in (ActionType.COMPLETE, ActionType.ANSWER):
            msg = f"COMPLETED: {action.text or 'No answer provided'}"
        
        return action, success, msg

    @property
    def is_task_complete(self) -> bool:
        """Check if the navigator signaled task completion."""
        if not self.memory._action_history:
            return False
        last = self.memory._action_history[-1]
        return last.action_type in ("complete", "answer")

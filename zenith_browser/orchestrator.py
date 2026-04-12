"""
Zenith Browser Agent — Main Orchestrator (V2)
===============================================
The conductor that ties everything together:
  1. Optionally runs Scout (API research) first — with Breadth×Depth
  2. Uses Planner to create a strategy — with Co-Planning approval
  3. Runs Navigator step-by-step under Planner's direction
  4. Uses Validator after each action
  5. Uses Action Guards for safety
  6. Detects loops and triggers replanning
  7. Cross-validates Scout vs Navigator findings
  8. Saves successful plans to Gallery

V2 Upgrades (from FOLDER_ANALYSIS.md blueprints):
  - Co-Planning: Agent proposes plan, user can approve/modify
  - Cross-Validation: Scout and Navigator findings are compared
  - Action Guards: Dangerous actions are blocked or need approval
  - DOM Context: Navigator receives DOM text alongside screenshots
  - Time-Awareness: Current date injected into all prompts
  - Parallel Scout: Scout can run in background during navigation

Inspired by:
  - nanobrowser — Planner/Navigator split
  - magentic-ui — Plan Learning, Co-Planning, Action Guards
  - surfer-h-cli — Validator pipeline
  - deep-research — Iterative research loop
"""

import asyncio
import time
from datetime import datetime
from typing import Optional, Dict, Any, List

from .config import ZenithConfig, get_default_config
from .browser import BrowserController
from .actions import ActionType
from .loop_detector import LoopDetector, StuckReason
from .state_memory import StateMemory
from .screenshot import ScreenshotDiffer
from .plan_gallery import PlanGallery, SavedPlan
from .guards import ActionGuard
from .cross_validator import CrossValidator, ValidatedFinding

# Model adapters
from .models import (
    FaraAdapter,
    MiniCPMOAdapter,
    AgentCPMAdapter,
    ReaderLMAdapter,
    Qwen3VLAdapter,
    GELabAdapter
)

# Agents
from .agents.planner import PlannerAgent
from .agents.navigator import NavigatorAgent
from .agents.validator import ValidatorAgent
from .agents.scout import ScoutAgent, ResearchConfig

# Tools
from .tools import huggingface, arxiv, github_api


class ZenithOrchestrator:
    """
    Main orchestrator for the Zenith Browser Agent.
    Coordinates all agents and manages the task lifecycle.
    """

    def __init__(self, config: Optional[ZenithConfig] = None):
        self.config = config or get_default_config()
        
        # Core systems
        self.memory = StateMemory()
        self.loop_detector = LoopDetector(
            max_same_action=self.config.safety.max_consecutive_same_action,
            max_scrolls=self.config.safety.max_consecutive_scrolls,
            max_same_url=self.config.safety.max_consecutive_same_url,
            max_failures=self.config.safety.max_failed_actions,
        )
        self.plan_gallery = PlanGallery()
        self.browser: Optional[BrowserController] = None
        self.guard = ActionGuard(interactive=True)
        self.cross_validator = CrossValidator()
        
        # Models (HF Native for VLM, Ollama/HF for others)
        self._navigator_model: Optional[FaraAdapter] = None
        self._planner_model: Optional[AgentCPMAdapter] = None
        self._validator_model: Optional[MiniCPMOAdapter] = None
        self._scout_model: Optional[AgentCPMAdapter] = None
        self._linguist_model: Optional[ReaderLMAdapter] = None
        
        # Agents (initialized after models load)
        self._planner: Optional[PlannerAgent] = None
        self._navigator: Optional[NavigatorAgent] = None
        self._validator: Optional[ValidatorAgent] = None
        self._scout: Optional[ScoutAgent] = None
        self._linguist: Optional[Any] = None # Or specialized agent

        # Co-Planning state
        self._co_planning_enabled = True
        self._plan_approved = False

    # ─── Model Loading ─────────────────────────────────────────

    def _load_models(self):
        """Initialize models. Navigator (VLM) is loaded first to claim GPU real estate."""
        print("\n📦 Initializing Zenith Model stack (HF Native + VRAM Priority)...")

        # 1. Navigator (Fara-7B) - CRITICAL: Load this first for VRAM
        print(f"🚀 [1/4] Navigator: {self.config.navigator_model}")
        nav_config = self.config.models.get(self.config.navigator_model)
        self._navigator_model = FaraAdapter(nav_config)
        self._navigator_model.load()

        # 2. Planner (AgentCPM-Explore)
        if self.config.agent.use_planner:
            print(f"🧠 [2/4] Planner: {self.config.planner_model}")
            plan_config = self.config.models.get(self.config.planner_model)
            self._planner_model = AgentCPMAdapter(plan_config)

        # 3. Validator (MiniCPM-o-4.5)
        if self.config.agent.use_validator:
            print(f"⚖️ [3/4] Validator: {self.config.validator_model}")
            val_config = self.config.models.get(self.config.validator_model)
            self._validator_model = MiniCPMOAdapter(val_config)

        # 4. Linguist (ReaderLM-v2)
        print(f"📖 [4/4] Linguist: {self.config.linguist_model}")
        ling_config = self.config.models.get(self.config.linguist_model)
        self._linguist_model = ReaderLMAdapter(ling_config)
        
        print("✅ Models ready (VLM claims GPU primary).\n")

    def _init_agents(self):
        """Initialize agents with loaded models."""
        # Navigator agent (Browser injected later)
        self._navigator = NavigatorAgent(
            model=self._navigator_model,
            browser=None, 
            memory=self.memory,
            loop_detector=self.loop_detector,
        )

        # Planner agent
        if self._planner_model:
            self._planner = PlannerAgent(
                model=self._planner_model,
                memory=self.memory,
            )

        # Validator agent
        if self._validator_model:
            self._validator = ValidatorAgent(model=self._validator_model)

        # Skip scout initialization here, we'll do it on-demand in Phase 1

    # ─── Main Execution ────────────────────────────────────────

    async def run(self, task: str) -> Dict[str, Any]:
        """
        Execute a task from start to finish.
        
        Pipeline:
          1. Load models (VRAM priority)
          2. Start browser
          3. Scout researches via APIs (Breadth×Depth)
          4. Planner creates strategy (with Co-Planning approval)
          5. Navigator executes steps (with DOM context)
          6. Validator checks each action
          7. Guard blocks dangerous actions
          8. Cross-validator merges all findings
          9. Report generated
        """
        now = datetime.now()
        print(f"\n{'='*60}")
        print(f"🚀 ZENITH BROWSER AGENT v2.0")
        print(f"📋 Task: {task}")
        print(f"📅 Date: {now.strftime('%B %d, %Y')} ({now.strftime('%A')})")
        print(f"{'='*60}\n")

        start_time = time.time()
        scout_findings_raw = []
        navigator_findings_raw = []
        
        try:
            # PHASE 0: Init core systems (Models loaded on-demand per phase)
            print("📦 Phase 0: Initializing core systems...")
            self._init_agents()

            # 3. Check Plan Gallery for similar past tasks
            gallery_context = self.plan_gallery.get_plan_context(task)
            if gallery_context:
                print(f"📚 Found similar past plans in gallery!")
                self.memory.set_plan(gallery_context)

            # 4. Run Scout (Phase 1)
            if self.config.agent.use_scout and self.config.agent.scout_first:
                print("\n🔍 Phase 1: Deep Research (Breadth×Depth)...")
                # Load scout model ONLY for this phase
                if not self._scout_model:
                    self._scout_model = AgentCPMAdapter(self.config.models.get("agentcpm_explore"))
                    self._scout_model.load()
                
                # Init scout agent
                self._scout = ScoutAgent(
                    model=self._scout_model,
                    memory=self.memory,
                    config=ResearchConfig(breadth=3, depth=2, max_findings=20, parallel=True, time_aware=True)
                )
                self._scout.register_tool("huggingface_search", huggingface.search_models)
                self._scout.register_tool("arxiv_search", arxiv.search_papers)
                self._scout.register_tool("github_search", github_api.search_repos)

                scout_findings = await self._run_scout(task)
                scout_findings_raw = [
                    {"title": f.title, "url": f.url, "description": f.description, "source": f.source}
                    for f in scout_findings
                ]
                
                # UNLOAD Scout to free VRAM for later models
                self._scout_model.unload()
                
                if scout_findings_raw:
                    print(f"📊 Scout found {len(scout_findings_raw)} results via API.")

            # 5. Create Plan (Phase 2)
            plan = None
            if self.config.agent.use_planner:
                print("\n📝 Phase 2: Creating Plan...")
                
                # Load planner model ONLY for this phase
                if not self._planner_model:
                    self._planner_model = AgentCPMAdapter(self.config.models.get(self.config.planner_model))
                self._planner_model.load()
                
                if not self._planner:
                    self._planner = PlannerAgent(model=self._planner_model, memory=self.memory)

                # No browser image yet, use placeholder or empty
                image = None
                
                date_context = f"Today is {now.strftime('%B %d, %Y')}. "
                scout_context = ""
                if scout_findings_raw:
                    scout_context = "\nAPI Research Results (already found):\n"
                    for sf in scout_findings_raw[:5]:
                        scout_context += f"  - {sf['title']}: {sf['description'][:100]}\n"

                plan = self._planner.create_plan(
                    task=f"{date_context}{task}{scout_context}",
                    current_url="",
                    page_title="",
                    image=image,
                )
                
                if not plan or len(plan.strip()) < 10:
                    print("⚠️ Planner returned empty plan. Falling back to default search strategy.")
                    plan = "1. Navigate to google.com\n2. Search for models\n3. Browse results"
                    self._planner._current_plan = plan
                
                print(f"📋 Plan:\n{plan}")

                # Unload Planner after initial plan is created (will reload for replanning)
                self._planner_model.unload()

                # Co-Planning: Ask user for approval
                if self._co_planning_enabled:
                    plan = await self._co_plan(plan)

            # 6. Force load Navigator and Validator for the main loop
            print("\n📦 Pre-loading Navigator and Validator...")
            if not self._navigator_model:
                self._navigator_model = FaraAdapter(self.config.models.get(self.config.navigator_model))
            self._navigator_model.load()
            
            if not self._validator_model:
                self._validator_model = MiniCPMOAdapter(self.config.models.get(self.config.validator_model))
            self._validator_model.load()
            
            # Ensure agents are using the potentially swapped models
            # Ensure agents are using the potentially swapped models
            if self._navigator and self._navigator_model:
                self._navigator.update_model(self._navigator_model)

            # 2. Start browser (MOVED HERE)
            print("🌐 Starting browser...")
            self.browser = BrowserController(self.config.browser)
            await self.browser.start()
            # Inject browser into navigator
            self._navigator.browser = self.browser

            # 6. Execute Navigation Loop (with DOM context)
            print("\n🏃 Phase 3: Browser Navigation...")
            nav_result = await self._navigation_loop(task, plan)
            navigator_findings_raw = nav_result.get("findings", [])

            # 7. Cross-Validate findings
            print("\n🔀 Phase 4: Cross-Validation...")
            validated = self.cross_validator.validate(
                scout_findings=scout_findings_raw,
                navigator_findings=navigator_findings_raw,
            )

            # 8. Linguist phase (Phase 5) - Deep Extraction
            extracted_report = ""
            if self._linguist_model and validated:
                print("\n📖 Phase 5: Deep Technical Extraction (ReaderLM)...")
                self._linguist_model.load()
                
                # Use current page or high-value URLs to extract content
                html = await self.browser.get_content()
                extracted_report = self._linguist_model.get_text_response(html)
                self._linguist_model.unload()
                print("📊 Linguist extraction complete.")

            report = self.cross_validator.generate_report(validated)
            if extracted_report:
                report = f"{report}\n\n## Deep Technical Extract\n{extracted_report}"
            print(report)

            # 8. Save successful plan to gallery
            elapsed = time.time() - start_time
            if nav_result.get("success") and self.config.agent.save_plans:
                self.plan_gallery.save_plan(SavedPlan(
                    task=task,
                    plan_text=plan or "",
                    steps_taken=self.memory.step_count,
                    elapsed_seconds=elapsed,
                    success=True,
                    urls_visited=list(self.memory.unique_urls),
                    queries_used=self.memory.tried_queries,
                    findings_count=len(validated),
                    model_used=self.config.navigator_model,
                ))

            # 9. Build final result
            result = {
                "success": nav_result.get("success", False),
                "answer": nav_result.get("answer", ""),
                "validated_findings": [
                    {
                        "title": vf.title,
                        "url": vf.url,
                        "description": vf.description,
                        "confidence": vf.confidence,
                        "sources": vf.sources,
                        "conflicts": vf.conflicts,
                    }
                    for vf in validated
                ],
                "cross_validation_report": report,
                "elapsed_seconds": elapsed,
                "session_summary": self.memory.get_summary(),
            }
            
            print(f"\n{'='*60}")
            print(f"{'✅ TASK COMPLETE' if result['success'] else '❌ TASK INCOMPLETE'}")
            print(f"⏱️  Time: {elapsed:.1f}s | Steps: {self.memory.step_count}")
            high_conf = sum(1 for vf in validated if vf.confidence == "HIGH")
            print(f"📊 Findings: {len(validated)} total ({high_conf} high confidence)")
            print(f"{'='*60}\n")
            
            return result

        except Exception as e:
            print(f"\n❌ Orchestrator error: {e}")
            import traceback
            traceback.print_exc()
            return {
                "success": False,
                "error": str(e),
                "session_summary": self.memory.get_summary(),
            }
        finally:
            if self.browser:
                await self.browser.stop()

    # ─── Co-Planning ───────────────────────────────────────────

    async def _co_plan(self, plan: str) -> str:
        """
        Present the plan to the user and allow modifications.
        From magentic-ui: "Agent proposes plan, human approves/modifies before execution."
        """
        print(f"\n🤝 CO-PLANNING — Review the proposed plan:")
        print(f"{'─'*40}")
        print(plan)
        print(f"{'─'*40}")
        
        try:
            response = input("\nOptions: [Enter] to approve, [r] to regenerate, or type modifications: ").strip()
            
            if response == "" or response.lower() == "y":
                print("✅ Plan approved!")
                self._plan_approved = True
                return plan
            elif response.lower() == "r":
                print("🔄 Regenerating plan...")
                # TODO: call planner again with different temperature
                return plan
            else:
                # User provided modifications — inject them into the plan
                modified_plan = f"{plan}\n\nUser modifications:\n{response}"
                print(f"✅ Plan modified with your input!")
                self._plan_approved = True
                return modified_plan
        except EOFError:
            print("✅ Auto-approved (non-interactive mode)")
            self._plan_approved = True
            return plan

    # ─── Navigation Loop ──────────────────────────────────────

    async def _navigation_loop(self, task: str, plan: Optional[str]) -> Dict[str, Any]:
        """
        Main navigation loop with DOM context, Guards, and Validator.
        """
        max_steps = self.config.safety.max_steps
        
        for step in range(1, max_steps + 1):
            print(f"\n--- Step {step}/{max_steps} ---")
            
            # Get current plan instruction
            plan_instruction = None
            if self._planner and self._planner.has_more_steps:
                plan_instruction = self._planner.get_current_step_instruction()
                if plan_instruction:
                    print(f"📋 Plan step: {plan_instruction}")

            # Get DOM context for the Brain
            dom_context = await self.browser.dom_capture()
            current_url = await self.browser.get_url()

            # Capture before screenshot (for validator)
            if self._validator:
                before_image, _ = await self.browser.take_screenshot_pil(save=False)
                self._validator.capture_before(before_image)

            # Execute navigation step (Navigator gets DOM + screenshot)
            action, success, message = await self._navigator.execute_step(
                task=task,
                plan_instruction=plan_instruction,
                dom_context=dom_context,
            )
            
            print(f"{'✅' if success else '❌'} {action.action_type.value}: {message}")

            # ─── ACTION GUARD CHECK ───────────────────────
            if success:
                # Get the text of the element being clicked (if DOM index)
                element_text = ""
                if action.element_index is not None and self.browser._dom_elements:
                    from .dom_utils import DOMParser
                    el = DOMParser.find_by_index(self.browser._dom_elements, action.element_index)
                    if el:
                        element_text = el.text

                guard_result = self.guard.check(action, current_url, element_text)
                if guard_result.blocked:
                    print(f"🛡️ BLOCKED: {guard_result.reason}")
                    continue
                elif guard_result.needs_approval:
                    approved = await self.guard.request_approval(guard_result)
                    if not approved:
                        print(f"🛡️ User denied action. Skipping.")
                        continue

            # Check for task completion
            if action.action_type in (ActionType.COMPLETE, ActionType.ANSWER):
                # IMPORTANT: Only return findings that were discovered BY THE NAVIGATOR
                # (Source starts with 'visual:')
                visual_findings = [
                    {"title": f.title, "url": f.url, "description": f.description, "source": f.source}
                    for f in self.memory.findings if f.source.startswith("visual:")
                ]
                return {
                    "success": True,
                    "answer": action.text or message,
                    "findings": visual_findings,
                }

            # Validate action (if validator enabled)
            if self._validator and success:
                after_image, _ = await self.browser.take_screenshot_pil(save=False)
                validation = self._validator.validate(
                    after_image=after_image,
                    expected_action=str(action),
                    task=task,
                )
                if not validation.get("success"):
                    print(f"⚠️ Validator: {validation.get('reason')}")
                    continue

            # Advance plan step if action succeeded
            if self._planner and success:
                self._planner.advance_step()

            # Check if stuck and need replanning
            if self.loop_detector.is_stuck:
                stuck = self.loop_detector.check()
                print(f"🔄 STUCK: {stuck.reason.value} — {stuck.suggestion}")
                
                if self._planner and self._planner.can_replan:
                    print("📝 Replanning...")
                    # RELOAD Planner for this step
                    self._planner_model.load()
                    
                    image, _ = await self.browser.take_screenshot_pil(save=False)
                    new_plan = self._planner.replan(
                        task=task,
                        failure_reason=stuck.suggestion,
                        current_url=await self.browser.get_url(),
                        image=image,
                    )
                    
                    # UNLOAD after replanning
                    self._planner_model.unload()
                    if new_plan:
                        print(f"📋 New plan:\n{new_plan}")
                        self.loop_detector.reset()
                    else:
                        print("❌ Max replans exceeded.")
                        break
                else:
                    self.loop_detector.reset()

        visual_findings = [
            {"title": f.title, "url": f.url, "description": f.description, "source": f.source}
            for f in self.memory.findings if f.source.startswith("visual:")
        ]
        return {
            "success": False,
            "answer": "Max steps reached without completion",
            "findings": visual_findings,
        }

    # ─── Scout Research ────────────────────────────────────────

    async def _run_scout(self, task: str) -> list:
        """Run the API Scout agent with Breadth×Depth."""
        if not self._scout:
            return []

        try:
            findings = await self._scout.research(task)
            return findings
        except Exception as e:
            print(f"⚠️ Scout error: {e}")
            return []

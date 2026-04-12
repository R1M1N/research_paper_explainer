"""
🚀 Mission Orchestrator
=======================

The heart of the Sentient RPE. Integrates Brain, Clients, and Harvester.
"""

import asyncio
import logging
from typing import Optional

from zenith_browser.agents.core_types import MissionIntent, IntentType, GoalStatus
from zenith_browser.agents.goal_reasoning import GoalTreeManager
from zenith_browser.agents.tactical_planner import MCTSPlanner
from zenith_browser.agents.self_healing import SelfHealingEngine
from backend.research.advanced_harvester import AdvancedHarvester
from zenith_browser.agents.domain_intelligence import DomainClassifier, QualityScorer
from zenith_browser.agents.judicial_analyst import JudicialSynthesizer

logger = logging.getLogger(__name__)

class MissionOrchestrator:
    """
    Coordinates the autonomous research loop.
    """
    
    def __init__(self):
        self.manager = GoalTreeManager()
        self.planner = MCTSPlanner(iterations=100)
        self.healer = SelfHealingEngine()
        self.harvester = AdvancedHarvester()
        self.classifier = DomainClassifier()
        self.scorer = QualityScorer()
        self.synthesizer = JudicialSynthesizer()

    async def execute_mission(self, raw_intent: str):
        """Standard research mission entry point."""
        intent = MissionIntent(
            primary_goal=raw_intent,
            raw_input=raw_intent,
            intent_type=IntentType.RESEARCH
        )
        
        tree = self.manager.create_tree(intent)
        logger.info(f"Mission started: {tree.name} ({len(tree.nodes)} steps)")
        
        while not tree.root.is_terminal:
            next_node = self.planner.select_next_action(tree)
            if not next_node:
                logger.info("No more actions available. Mission complete or stalled.")
                break
                
            logger.info(f"Executing: {next_node.name}...")
            next_node.status = GoalStatus.IN_PROGRESS
            
            try:
                # 🛠️ ACTION MAPPING
                if next_node.action_name == "search_source":
                    # For now, we integrate with our harvester instead of individual searches
                    # to leverage the citation graph logic
                    await self.harvester.harvest_recursive(
                        seed_query=next_node.action_params.get("query", ""),
                        max_depth=1,
                        limit_per_level=5
                    )
                    next_node.status = GoalStatus.COMPLETED
                else:
                    # Default: mock completion for steps not yet fully mapped
                    await asyncio.sleep(1)
                    next_node.status = GoalStatus.COMPLETED
                
            except Exception as e:
                logger.error(f"Action failed: {e}")
                failure_type = self.healer.diagnose(next_node, str(e))
                recovery = await self.healer.get_recovery_action(next_node, failure_type)
                
                if recovery and recovery["action"] == "wait_and_retry":
                    await asyncio.sleep(recovery["params"]["seconds"])
                    next_node.status = GoalStatus.PENDING # Ready for replan
                else:
                    next_node.status = GoalStatus.FAILED
            
            self.manager.propagate_status(tree.id, next_node.id)
            
        # 🏁 TIER 5: POST-MISSION ANALYSIS & SYNTHESIS
        logger.info("🏁 MISSION COMPLETE. ENTERING JUDICIAL ANALYSIS...")
        
        # 1. Gather results
        papers = list(self.harvester.graph["nodes"].values())
        
        # 2. Score and Classify
        for paper in papers:
            paper["domains"] = self.classifier.classify(f"{paper.get('title')} {paper.get('abstract')}")
            assessment = self.scorer.assess_paper_quality(paper)
            paper["quality_score"] = assessment["score"]
            paper["verdict"] = assessment["verdict"]
            
        # 3. Judicial Synthesis
        report = self.synthesizer.synthesize_champion_insight(papers)
        
        logger.info(f"🏆 MISSION CHAMPION: {report['mission_champion']['title']}")
        logger.info(f"⚖️ FINAL VERDICT: {report['final_verdict']}")
        
        logger.info(f"Mission finished with status: {tree.root.status}")
        return report

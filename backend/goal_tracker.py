"""
Goal-Oriented Research Tracker

Monitors research progress toward specific objectives (e.g., "Find SOTA for RAG")
and decides when the AI has achieved sufficient confidence to terminate.
"""

import logging
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
import json
from pathlib import Path

logger = logging.getLogger(__name__)

@dataclass
class ResearchGoal:
    """A specific research objective"""
    goal_id: str
    description: str
    target_papers: List[str] = field(default_factory=list)
    confidence_threshold: float = 0.95  # Stop when this confident
    current_confidence: float = 0.0
    findings: List[str] = field(default_factory=list)
    comparisons_made: int = 0
    iterations_completed: int = 0
    status: str = "active"  # active, completed, stalled
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal_id": self.goal_id,
            "description": self.description,
            "confidence": self.current_confidence,
            "progress": f"{self.comparisons_made} comparisons in {self.iterations_completed} iterations",
            "status": self.status,
            "findings_count": len(self.findings)
        }

class GoalTracker:
    """
    Tracks research goals and determines when sufficient research is complete.
    
    Example Usage:
        tracker = GoalTracker()
        goal = tracker.create_goal(
            "Find SOTA chunking method",
            target_papers=["hi_chunk", "llamaindex", "langchain"]
        )
        
        # After each iteration
        tracker.update_progress(goal.goal_id, iteration=50, confidence=0.87)
        
        if tracker.is_goal_achieved(goal.goal_id):
            print("Research complete!")
    """
    
    def __init__(self, persist_dir: str = "./data/research_goals"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.goals: Dict[str, ResearchGoal] = {}
        self._load_goals()
        logger.info(f"🎯 Goal Tracker initialized")
    
    def create_goal(
        self,
        description: str,
        target_papers: Optional[List[str]] = None,
        confidence_threshold: float = 0.95
    ) -> ResearchGoal:
        """Create a new research goal"""
        goal_id = f"goal_{len(self.goals)}_{datetime.now().timestamp()}"
        
        goal = ResearchGoal(
            goal_id=goal_id,
            description=description,
            target_papers=target_papers or [],
            confidence_threshold=confidence_threshold
        )
        
        self.goals[goal_id] = goal
        self._save_goals()
        
        logger.info(f"Created research goal: {description}")
        return goal
    
    def update_progress(
        self,
        goal_id: str,
        iteration: int,
        confidence: Optional[float] = None,
        new_finding: Optional[str] = None
    ):
        """Update progress on a goal"""
        if goal_id not in self.goals:
            logger.warning(f"Goal {goal_id} not found")
            return
        
        goal = self.goals[goal_id]
        goal.iterations_completed = iteration
        
        if confidence is not None:
            goal.current_confidence = confidence
        
        if new_finding:
            goal.findings.append(new_finding)
        
        # Auto-update status
        if goal.current_confidence >= goal.confidence_threshold:
            goal.status = "completed"
            logger.info(f"🎉 Goal achieved: {goal.description}")
        elif iteration > 1000 and goal.current_confidence < 0.5:
            goal.status = "stalled"
            logger.warning(f"Goal may be stalled: {goal.description}")
        
        self._save_goals()
    
    def add_comparison(self, goal_id: str, paper_a: str, paper_b: str, winner: str):
        """Record a comparison between approaches"""
        if goal_id not in self.goals:
            return
        
        goal = self.goals[goal_id]
        goal.comparisons_made += 1
        
        # Simple confidence heuristic: more comparisons = higher confidence
        # In production, this would use LLM to assess confidence
        goal.current_confidence = min(0.99, goal.comparisons_made / (len(goal.target_papers) * 2))
        
        self._save_goals()
    
    def is_goal_achieved(self, goal_id: str) -> bool:
        """Check if a goal has been achieved"""
        if goal_id not in self.goals:
            return False
        return self.goals[goal_id].status == "completed"
    
    def get_active_goals(self) -> List[ResearchGoal]:
        """Get all active research goals"""
        return [g for g in self.goals.values() if g.status == "active"]
    
    def get_goal_summary(self, goal_id: str) -> Dict[str, Any]:
        """Get detailed summary of a goal"""
        if goal_id not in self.goals:
            return {}
        return self.goals[goal_id].to_dict()
    
    def should_continue_research(self, goal_id: str, max_iterations: int = 10000) -> bool:
        """
        Determine if research should continue.
        
        Returns False if:
        - Goal is achieved
        - Max iterations reached
        - Goal is stalled
        """
        if goal_id not in self.goals:
            return False
        
        goal = self.goals[goal_id]
        
        if goal.status == "completed":
            return False
        
        if goal.iterations_completed >= max_iterations:
            logger.warning(f"Max iterations reached for goal: {goal.description}")
            return False
        
        if goal.status == "stalled":
            return False
        
        return True
    
    def _save_goals(self):
        """Persist goals to disk"""
        save_path = self.persist_dir / "goals.json"
        data = {
            goal_id: {
                "goal_id": g.goal_id,
                "description": g.description,
                "target_papers": g.target_papers,
                "confidence_threshold": g.confidence_threshold,
                "current_confidence": g.current_confidence,
                "findings": g.findings,
                "comparisons_made": g.comparisons_made,
                "iterations_completed": g.iterations_completed,
                "status": g.status,
                "created_at": g.created_at
            }
            for goal_id, g in self.goals.items()
        }
        
        with open(save_path, 'w') as f:
            json.dump(data, f, indent=2)
    
    def _load_goals(self):
        """Load persisted goals"""
        save_path = self.persist_dir / "goals.json"
        if not save_path.exists():
            return
        
        try:
            with open(save_path, 'r') as f:
                data = json.load(f)
            
            for goal_id, goal_data in data.items():
                self.goals[goal_id] = ResearchGoal(**goal_data)
            
            logger.info(f"Loaded {len(self.goals)} research goals")
        except Exception as e:
            logger.error(f"Failed to load goals: {e}")

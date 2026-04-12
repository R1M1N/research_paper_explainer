"""
🌳 Goal Tree Manager
====================

Hierarchical goal decomposition for research tasks.
Adapted from ZenithOS for RPE.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .core_types import (
    GoalNode,
    GoalNodeType,
    GoalStatus,
    GoalTree,
    MissionIntent,
    IntentType,
)

logger = logging.getLogger(__name__)

class GoalDecomposer:
    """
    Decomposes mission intents into hierarchical goal trees.
    """
    
    def __init__(self):
        self.max_depth = 5
    
    def decompose(self, intent: MissionIntent) -> GoalTree:
        """Decompose a mission intent into a complete goal tree."""
        logger.info(f"Decomposing research intent: {intent.primary_goal}")
        
        # Create root node
        root = GoalNode(
            name=f"Research: {intent.primary_goal[:50]}",
            description=intent.raw_input,
            node_type=GoalNodeType.SEQUENCE,
            priority=1.0,
        )
        
        # Create tree
        tree = GoalTree(
            mission_id=intent.id,
            root_id=root.id,
            name=intent.primary_goal,
            description=intent.raw_input,
        )
        tree.nodes[root.id] = root
        
        # Standard Research Decomposition
        self._decompose_research(tree, root, intent)
        
        return tree

    def _decompose_research(self, tree: GoalTree, parent: GoalNode, intent: MissionIntent):
        """Hierarchical decomposition of the RPE research pipeline."""
        
        # 1. Discovery & Transcription (The Eyes)
        transcription = GoalNode(
            name="Transcription",
            description="Process PDF via VLM and extract metadata",
            node_type=GoalNodeType.SEQUENCE,
            priority=1.0,
        )
        tree.nodes[transcription.id] = transcription
        transcription.parent_id = parent.id
        parent.children_ids.append(transcription.id)
        
        # 1.1 VLM Transcription
        vlm_node = GoalNode(
            name="VLM Parsing",
            description="MiniCPM-o-4.5 transcription",
            node_type=GoalNodeType.LEAF,
            action_name="action_parse_vlm",
            priority=1.0
        )
        tree.nodes[vlm_node.id] = vlm_node
        vlm_node.parent_id = transcription.id
        transcription.children_ids.append(vlm_node.id)

        # 2. Extraction Phase (The Ingredients)
        extraction = GoalNode(
            name="Extraction",
            description="High-fidelity parsing via ReaderLM/Schematron",
            node_type=GoalNodeType.LEAF,
            action_name="action_extract_ingredients",
            dependencies={vlm_node.id},
            priority=0.9,
        )
        tree.nodes[extraction.id] = extraction
        extraction.parent_id = parent.id
        parent.children_ids.append(extraction.id)
        
        # 3. Indexing Phase (The Memory)
        indexing = GoalNode(
            name="Indexing",
            description="Dual-embedding vector storage",
            node_type=GoalNodeType.LEAF,
            action_name="action_index_paper",
            dependencies={extraction.id},
            priority=0.8,
        )
        tree.nodes[indexing.id] = indexing
        indexing.parent_id = parent.id
        parent.children_ids.append(indexing.id)

        # 3. Discovery Phase (The Senses)
        discovery = GoalNode(
            name="Web Discovery",
            description="Sentient web search and multi-engine discovery",
            node_type=GoalNodeType.LEAF,
            action_name="action_discovery_web",
            dependencies={vlm_node.id}, # Can start after basic parsing
            priority=0.8,
        )
        tree.nodes[discovery.id] = discovery
        discovery.parent_id = parent.id
        parent.children_ids.append(discovery.id)

        # 4. Archaeology Phase (The Deep Roots)
        archaeology = GoalNode(
            name="Archaeology",
            description="Graph-RAG implementation mining from local repos",
            node_type=GoalNodeType.LEAF,
            action_name="action_code_archaeology",
            dependencies={indexing.id},
            priority=0.85,
        )
        tree.nodes[archaeology.id] = archaeology
        archaeology.parent_id = parent.id
        parent.children_ids.append(archaeology.id)
        
        # 5. Synthesis Phase (The Report)
        synthesis = GoalNode(
            name="Synthesis",
            description="Expert report via AgentCPM-Report",
            node_type=GoalNodeType.LEAF,
            dependencies={indexing.id, archaeology.id, discovery.id},
            priority=0.7,
            action_name="action_synthesize"
        )
        tree.nodes[synthesis.id] = synthesis
        synthesis.parent_id = parent.id
        parent.children_ids.append(synthesis.id)

        # 5. Validation Phase (SF-Cycle)
        validation = GoalNode(
            name="Validation",
            description="Goal validation via Nemotron-14B",
            node_type=GoalNodeType.LEAF,
            dependencies={synthesis.id},
            priority=0.6,
            action_name="action_validate"
        )
        tree.nodes[validation.id] = validation
        validation.parent_id = parent.id
        parent.children_ids.append(validation.id)

class GoalTreeManager:
    """Manages goal tree lifecycle and status propagation."""
    
    def __init__(self):
        self.trees: Dict[str, GoalTree] = {}
        self.decomposer = GoalDecomposer()
    
    def create_tree(self, intent: MissionIntent) -> GoalTree:
        tree = self.decomposer.decompose(intent)
        self.trees[tree.id] = tree
        return tree
    
    def propagate_status(self, tree_id: str, node_id: str):
        """Propagate completion/failure up the tree."""
        tree = self.trees.get(tree_id)
        if not tree: return
        
        node = tree.nodes.get(node_id)
        if not node or not node.parent_id: return
        
        parent = tree.nodes.get(node.parent_id)
        if not parent: return
        
        children = [tree.nodes[cid] for cid in parent.children_ids]
        statuses = [c.status for c in children]
        
        if parent.node_type in (GoalNodeType.AND, GoalNodeType.SEQUENCE, GoalNodeType.PARALLEL):
            if all(s == GoalStatus.COMPLETED for s in statuses):
                parent.status = GoalStatus.COMPLETED
            elif any(s == GoalStatus.FAILED for s in statuses):
                parent.status = GoalStatus.FAILED
        elif parent.node_type == GoalNodeType.OR:
            if any(s == GoalStatus.COMPLETED for s in statuses):
                parent.status = GoalStatus.COMPLETED
                # Skip others
                for c in children:
                    if c.status == GoalStatus.PENDING:
                        c.status = GoalStatus.SKIPPED
            elif all(s == GoalStatus.FAILED for s in statuses):
                parent.status = GoalStatus.FAILED
        
        self.propagate_status(tree_id, parent.id)

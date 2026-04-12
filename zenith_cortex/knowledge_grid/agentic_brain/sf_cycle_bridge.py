"""
🔗 SF-Cycle Bridge & Feature Synthesis
======================================

Bridge between AgenticBrain research discoveries and the SF-Cycle synthesis engine.

Responsibilities:
- Convert research findings to Feature Specifications
- Auto-trigger synthesis on high-utility patterns
- Vector store interface for semantic pattern matching
- Utility scoring framework

Designed to integrate with ZenithOS's centralized Vector DB (Context Fabric).
"""

from __future__ import annotations

import json
import logging
import hashlib
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Protocol
import threading

logger = logging.getLogger(__name__)


# =============================================================================
# VECTOR STORE INTERFACE (Context Fabric Integration)
# =============================================================================

class VectorStoreProtocol(Protocol):
    """
    Protocol for ZenithOS centralized vector store.
    
    This interface allows AgenticBrain to plug into the OS-wide
    Context Fabric vector database used by all organs.
    """
    
    def upsert(
        self,
        collection: str,
        ids: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        documents: List[str],
    ) -> None:
        """Upsert vectors into the store."""
        ...
    
    def query(
        self,
        collection: str,
        query_embedding: List[float],
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Query similar vectors."""
        ...
    
    def delete(
        self,
        collection: str,
        ids: List[str],
    ) -> None:
        """Delete vectors by ID."""
        ...


class LocalVectorStore:
    """
    Local in-memory vector store fallback.
    
    Used when Context Fabric is not available.
    Replace with ChromaDB/Qdrant/Pinecone in production.
    """
    
    def __init__(self):
        self.collections: Dict[str, Dict[str, Any]] = {}
        self._lock = threading.Lock()
    
    def upsert(
        self,
        collection: str,
        ids: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict[str, Any]],
        documents: List[str],
    ):
        with self._lock:
            if collection not in self.collections:
                self.collections[collection] = {
                    "ids": [], "embeddings": [], 
                    "metadatas": [], "documents": []
                }
            
            col = self.collections[collection]
            for i, id_ in enumerate(ids):
                if id_ in col["ids"]:
                    idx = col["ids"].index(id_)
                    col["embeddings"][idx] = embeddings[i]
                    col["metadatas"][idx] = metadatas[i]
                    col["documents"][idx] = documents[i]
                else:
                    col["ids"].append(id_)
                    col["embeddings"].append(embeddings[i])
                    col["metadatas"].append(metadatas[i])
                    col["documents"].append(documents[i])
    
    def query(
        self,
        collection: str,
        query_embedding: List[float],
        n_results: int = 10,
        where: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        with self._lock:
            if collection not in self.collections:
                return {"ids": [[]], "distances": [[]], "metadatas": [[]]}
            
            col = self.collections[collection]
            
            # Compute cosine similarities
            similarities = []
            for i, emb in enumerate(col["embeddings"]):
                sim = self._cosine_similarity(query_embedding, emb)
                
                # Apply where filter
                if where:
                    meta = col["metadatas"][i]
                    if not self._matches_filter(meta, where):
                        continue
                
                similarities.append((i, sim))
            
            # Sort by similarity
            similarities.sort(key=lambda x: -x[1])
            top_n = similarities[:n_results]
            
            return {
                "ids": [[col["ids"][i] for i, _ in top_n]],
                "distances": [[1 - sim for _, sim in top_n]],
                "metadatas": [[col["metadatas"][i] for i, _ in top_n]],
                "documents": [[col["documents"][i] for i, _ in top_n]],
            }
    
    def delete(self, collection: str, ids: List[str]):
        with self._lock:
            if collection not in self.collections:
                return
            col = self.collections[collection]
            for id_ in ids:
                if id_ in col["ids"]:
                    idx = col["ids"].index(id_)
                    for key in col:
                        col[key].pop(idx)
    
    def _cosine_similarity(self, a: List[float], b: List[float]) -> float:
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        return dot / (norm_a * norm_b + 1e-8)
    
    def _matches_filter(self, meta: Dict, where: Dict) -> bool:
        for key, value in where.items():
            if key not in meta or meta[key] != value:
                return False
        return True


# =============================================================================
# UTILITY SCORING FRAMEWORK
# =============================================================================

class UtilityScoringDimension(Enum):
    """Dimensions for utility scoring."""
    SUCCESS_RATE = "success_rate"        # Historical success rate
    EFFICIENCY = "efficiency"            # Time/resource efficiency
    QUALITY = "quality"                  # Output quality score
    NOVELTY = "novelty"                  # How novel/unique
    APPLICABILITY = "applicability"      # Cross-domain applicability
    CONFIDENCE = "confidence"            # Statistical confidence


@dataclass
class UtilityScore:
    """Multi-dimensional utility score."""
    overall: float = 0.0
    dimensions: Dict[str, float] = field(default_factory=dict)
    factors: Dict[str, Any] = field(default_factory=dict)
    computed_at: datetime = field(default_factory=datetime.utcnow)
    
    @classmethod
    def compute(
        cls,
        success_rate: float = 0.5,
        avg_time_seconds: float = 60.0,
        quality_score: float = 0.5,
        usage_count: int = 1,
        novelty_score: float = 0.5,
    ) -> "UtilityScore":
        """Compute utility score from factors."""
        # Normalize time (60s baseline)
        efficiency = min(60.0 / max(avg_time_seconds, 1.0), 2.0) / 2.0
        
        # Confidence from usage count
        confidence = min(usage_count / 20.0, 1.0)
        
        dimensions = {
            UtilityScoringDimension.SUCCESS_RATE.value: success_rate,
            UtilityScoringDimension.EFFICIENCY.value: efficiency,
            UtilityScoringDimension.QUALITY.value: quality_score,
            UtilityScoringDimension.NOVELTY.value: novelty_score,
            UtilityScoringDimension.CONFIDENCE.value: confidence,
        }
        
        # Weighted overall score
        weights = {
            UtilityScoringDimension.SUCCESS_RATE.value: 0.30,
            UtilityScoringDimension.EFFICIENCY.value: 0.15,
            UtilityScoringDimension.QUALITY.value: 0.25,
            UtilityScoringDimension.NOVELTY.value: 0.15,
            UtilityScoringDimension.CONFIDENCE.value: 0.15,
        }
        
        overall = sum(
            dimensions.get(dim, 0) * weight 
            for dim, weight in weights.items()
        )
        
        return cls(
            overall=overall,
            dimensions=dimensions,
            factors={
                "success_rate": success_rate,
                "avg_time_seconds": avg_time_seconds,
                "quality_score": quality_score,
                "usage_count": usage_count,
                "novelty_score": novelty_score,
            }
        )


# =============================================================================
# FEATURE SPECIFICATION (SF-Cycle Input)
# =============================================================================

class FeatureCategory(Enum):
    """Categories for SF-Cycle feature specs."""
    TECHNIQUE = "technique"          # Algorithm/method
    ARCHITECTURE = "architecture"    # System design pattern
    API_PATTERN = "api_pattern"      # API interaction pattern
    DATA_STRUCTURE = "data_structure"
    INTEGRATION = "integration"      # Cross-system integration
    OPTIMIZATION = "optimization"    # Performance optimization


@dataclass
class FeatureSpec:
    """
    Feature specification for SF-Cycle synthesis.
    
    This is the bridge format between research discoveries
    and the synthesis engine.
    """
    id: str
    name: str
    category: FeatureCategory
    description: str
    
    # Source information
    source_patterns: List[str]  # Pattern IDs that led to this
    source_domains: List[str]
    source_urls: List[str]
    
    # Extracted knowledge
    key_concepts: List[str]
    implementation_hints: List[str]
    code_snippets: List[str]
    
    # Scoring
    utility_score: UtilityScore
    priority: int = 5  # 1-10
    
    # Synthesis status
    status: str = "pending"  # pending, queued, synthesizing, complete, rejected
    synthesized_at: Optional[datetime] = None
    synthesis_output_path: Optional[str] = None
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "source_patterns": self.source_patterns,
            "source_domains": self.source_domains,
            "source_urls": self.source_urls,
            "key_concepts": self.key_concepts,
            "implementation_hints": self.implementation_hints,
            "code_snippets": self.code_snippets,
            "utility_score": self.utility_score.overall,
            "priority": self.priority,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
        }


# =============================================================================
# RESEARCH TO FEATURE SPEC CONVERTER
# =============================================================================

class ResearchToFeatureConverter:
    """
    Converts research discoveries into Feature Specifications
    for the SF-Cycle synthesis engine.
    """
    
    def __init__(
        self,
        embedding_fn: Optional[Callable[[str], List[float]]] = None,
    ):
        self.embedding_fn = embedding_fn or self._default_embedding
    
    def convert(
        self,
        pattern_name: str,
        pattern_type: str,
        description: str,
        sources: List[str],
        urls: List[str],
        extracted_data: Dict[str, Any],
        utility: UtilityScore,
    ) -> FeatureSpec:
        """Convert a discovered pattern to a FeatureSpec."""
        
        # Determine category
        category = self._infer_category(pattern_type, description)
        
        # Extract key concepts
        key_concepts = extracted_data.get("concepts", [])
        if not key_concepts:
            key_concepts = self._extract_concepts(description)
        
        # Extract implementation hints
        hints = extracted_data.get("implementation_hints", [])
        if not hints:
            hints = self._generate_hints(description, pattern_type)
        
        # Generate ID
        spec_id = self._generate_id(pattern_name, sources)
        
        # Compute priority from utility
        priority = min(10, max(1, int(utility.overall * 10)))
        
        return FeatureSpec(
            id=spec_id,
            name=pattern_name,
            category=category,
            description=description,
            source_patterns=[pattern_name],
            source_domains=sources,
            source_urls=urls[:10],
            key_concepts=key_concepts[:10],
            implementation_hints=hints[:5],
            code_snippets=extracted_data.get("code_snippets", [])[:5],
            utility_score=utility,
            priority=priority,
        )
    
    def _infer_category(self, pattern_type: str, description: str) -> FeatureCategory:
        """Infer feature category from pattern type and description."""
        desc_lower = description.lower()
        
        if "architecture" in pattern_type or "design" in desc_lower:
            return FeatureCategory.ARCHITECTURE
        if "api" in pattern_type or "endpoint" in desc_lower:
            return FeatureCategory.API_PATTERN
        if "struct" in pattern_type or "data" in desc_lower:
            return FeatureCategory.DATA_STRUCTURE
        if "integrat" in desc_lower or "bridge" in desc_lower:
            return FeatureCategory.INTEGRATION
        if "optim" in desc_lower or "performance" in desc_lower:
            return FeatureCategory.OPTIMIZATION
        
        return FeatureCategory.TECHNIQUE
    
    def _extract_concepts(self, text: str) -> List[str]:
        """Extract key concepts from text."""
        # Simple keyword extraction
        import re
        words = re.findall(r'\b[A-Za-z]{4,}\b', text)
        
        # Filter common words
        stopwords = {'that', 'this', 'with', 'from', 'have', 'been', 'were', 'will'}
        concepts = [w.lower() for w in words if w.lower() not in stopwords]
        
        # Unique, preserve order
        seen = set()
        unique = []
        for c in concepts:
            if c not in seen:
                seen.add(c)
                unique.append(c)
        
        return unique[:10]
    
    def _generate_hints(self, description: str, pattern_type: str) -> List[str]:
        """Generate implementation hints."""
        hints = []
        
        if "async" in description.lower():
            hints.append("Use asyncio for concurrent operations")
        if "cache" in description.lower():
            hints.append("Implement with LRU or TTL caching")
        if "retry" in description.lower():
            hints.append("Use exponential backoff for retries")
        if "rate" in description.lower():
            hints.append("Implement rate limiting with token bucket")
        
        if not hints:
            hints.append(f"Implement as {pattern_type} pattern")
        
        return hints
    
    def _generate_id(self, name: str, sources: List[str]) -> str:
        """Generate unique feature spec ID."""
        content = f"{name}:{','.join(sorted(sources))}"
        return hashlib.sha256(content.encode()).hexdigest()[:12]
    
    def _default_embedding(self, text: str) -> List[float]:
        """Default embedding (placeholder - use sentence-transformers in prod)."""
        # Simple hash-based pseudo-embedding
        h = hashlib.sha256(text.encode()).digest()
        return [b / 255.0 for b in h[:64]]  # 64-dim


# =============================================================================
# AUTO-SYNTHESIS TRIGGER
# =============================================================================

class SynthesisTrigger:
    """
    Auto-triggers SF-Cycle synthesis when high-utility patterns are discovered.
    """
    
    def __init__(
        self,
        utility_threshold: float = 0.7,
        min_occurrences: int = 3,
        synthesis_callback: Optional[Callable[[FeatureSpec], None]] = None,
    ):
        self.utility_threshold = utility_threshold
        self.min_occurrences = min_occurrences
        self.synthesis_callback = synthesis_callback
        self.pending_specs: List[FeatureSpec] = []
        self.queued_ids: set = set()
        self._lock = threading.Lock()
    
    def evaluate(
        self,
        spec: FeatureSpec,
        occurrences: int = 1,
    ) -> bool:
        """
        Evaluate if a feature spec should trigger synthesis.
        
        Returns True if synthesis was triggered.
        """
        # Check thresholds
        if spec.utility_score.overall < self.utility_threshold:
            return False
        
        if occurrences < self.min_occurrences:
            with self._lock:
                if spec.id not in self.queued_ids:
                    self.pending_specs.append(spec)
            return False
        
        # Trigger synthesis
        return self._trigger(spec)
    
    def _trigger(self, spec: FeatureSpec) -> bool:
        """Trigger synthesis for a feature spec."""
        with self._lock:
            if spec.id in self.queued_ids:
                return False
            
            self.queued_ids.add(spec.id)
            spec.status = "queued"
        
        logger.info(f"Auto-triggering synthesis for: {spec.name} (utility={spec.utility_score.overall:.2f})")
        
        if self.synthesis_callback:
            try:
                self.synthesis_callback(spec)
                return True
            except Exception as e:
                logger.error(f"Synthesis trigger failed: {e}")
                spec.status = "pending"
                return False
        
        return True
    
    def get_pending(self) -> List[FeatureSpec]:
        """Get pending specs awaiting more occurrences."""
        with self._lock:
            return list(self.pending_specs)
    
    def force_synthesis(self, spec_id: str) -> bool:
        """Force synthesis for a pending spec."""
        with self._lock:
            for spec in self.pending_specs:
                if spec.id == spec_id:
                    self.pending_specs.remove(spec)
                    return self._trigger(spec)
        return False


# =============================================================================
# SF-CYCLE BRIDGE (INTEGRATED)
# =============================================================================

class SFCycleBridge:
    """
    Complete bridge between AgenticBrain and SF-Cycle synthesis.
    
    Manages:
    - Pattern discovery tracking
    - Feature spec generation
    - Auto-synthesis triggering
    - Vector store for semantic search
    """
    
    def __init__(
        self,
        vector_store: Optional[VectorStoreProtocol] = None,
        synthesis_output_dir: Optional[Path] = None,
        auto_trigger: bool = True,
    ):
        self.vector_store = vector_store or LocalVectorStore()
        self.converter = ResearchToFeatureConverter()
        self.trigger = SynthesisTrigger(
            synthesis_callback=self._on_synthesis_triggered if auto_trigger else None
        )
        self.synthesis_output_dir = synthesis_output_dir
        
        # Track discoveries
        self.pattern_occurrences: Dict[str, int] = {}
        self._lock = threading.Lock()
    
    def record_discovery(
        self,
        pattern_name: str,
        pattern_type: str,
        description: str,
        sources: List[str],
        urls: List[str],
        extracted_data: Dict[str, Any],
        utility_factors: Dict[str, float],
    ) -> Optional[FeatureSpec]:
        """
        Record a research discovery and potentially trigger synthesis.
        
        Returns FeatureSpec if synthesis was triggered.
        """
        # Compute utility
        utility = UtilityScore.compute(**utility_factors)
        
        # Convert to feature spec
        spec = self.converter.convert(
            pattern_name=pattern_name,
            pattern_type=pattern_type,
            description=description,
            sources=sources,
            urls=urls,
            extracted_data=extracted_data,
            utility=utility,
        )
        
        # Track occurrences
        with self._lock:
            self.pattern_occurrences[spec.id] = (
                self.pattern_occurrences.get(spec.id, 0) + 1
            )
            occurrences = self.pattern_occurrences[spec.id]
        
        # Store in vector DB
        self._store_pattern(spec)
        
        # Evaluate for auto-synthesis
        if self.trigger.evaluate(spec, occurrences):
            return spec
        
        return None
    
    def search_patterns(
        self,
        query: str,
        n_results: int = 10,
        category: Optional[FeatureCategory] = None,
    ) -> List[Dict[str, Any]]:
        """Search for similar patterns in vector store."""
        # Get embedding
        embedding = self.converter._default_embedding(query)
        
        # Build filter
        where = {}
        if category:
            where["category"] = category.value
        
        # Query
        results = self.vector_store.query(
            collection="discovered_patterns",
            query_embedding=embedding,
            n_results=n_results,
            where=where if where else None,
        )
        
        return [
            {"id": id_, "metadata": meta, "document": doc}
            for id_, meta, doc in zip(
                results["ids"][0],
                results["metadatas"][0],
                results["documents"][0],
            )
        ]
    
    def _store_pattern(self, spec: FeatureSpec):
        """Store pattern in vector DB."""
        doc = f"{spec.name}: {spec.description}"
        embedding = self.converter._default_embedding(doc)
        
        self.vector_store.upsert(
            collection="discovered_patterns",
            ids=[spec.id],
            embeddings=[embedding],
            metadatas=[{
                "name": spec.name,
                "category": spec.category.value,
                "utility": spec.utility_score.overall,
                "priority": spec.priority,
                "status": spec.status,
            }],
            documents=[doc],
        )
    
    def _on_synthesis_triggered(self, spec: FeatureSpec):
        """Called when synthesis is auto-triggered."""
        logger.info(f"Synthesis triggered for: {spec.name}")
        
        # Write feature spec to synthesis queue
        if self.synthesis_output_dir:
            output_path = self.synthesis_output_dir / f"{spec.id}_spec.json"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(json.dumps(spec.to_dict(), indent=2))
            spec.synthesis_output_path = str(output_path)
            logger.info(f"Feature spec written to: {output_path}")
    
    def get_synthesis_queue(self) -> List[FeatureSpec]:
        """Get specs queued for synthesis."""
        return [s for s in self.trigger.pending_specs if s.status == "queued"]
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get bridge statistics."""
        return {
            "patterns_discovered": len(self.pattern_occurrences),
            "pending_synthesis": len(self.trigger.pending_specs),
            "queued_synthesis": len(self.trigger.queued_ids),
        }

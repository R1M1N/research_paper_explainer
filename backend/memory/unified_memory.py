"""
🧠 Unified Memory — The Context Fabric
=======================================

Single access point for ALL memory layers in the system.
Implements the ZenithOS "Context Fabric" concept: one interface,
four persistence tiers, automatic routing.

MEMORY LAYERS:
    L1 (Ephemeral) — StateMemory
        Session-only: visited URLs, queries, actions, findings.
        Dies when session ends. Fastest access.
        Source: zenith_browser/state_memory.py

    L2 (Hot) — ThoughtMemory
        Current reasoning & insights in ChromaDB vectors.
        Persists across restarts but focused on active research.
        Source: backend/thought_memory.py

    L3 (Warm) — StrategicMemory
        Domain reputation tracking & success pattern learning.
        In-memory but synced to L4 on persist().
        Source: zenith_cortex/.../strategic_memory.py

    L4 (Cold) — CrossSessionDB
        SQLite-backed persistent storage.
        Domain reputation, success patterns, discovered patterns.
        Survives everything. Slowest but most durable.
        Source: zenith_cortex/.../cross_session_memory.py

ROUTING STRATEGY:
    remember() → Routes to appropriate layer(s) based on content type:
        "observation" / "url" / "action"  → L1 (ephemeral)
        "insight" / "reasoning" / "thought" → L2 (hot, vectorized)
        "domain_rep" / "pattern"           → L3 (warm, strategic)
        "session_result" / "persistent"     → L4 (cold, durable)

    recall() → Searches layers based on scope:
        "session"    → L1 only
        "recent"     → L1 + L2
        "strategic"  → L3 + L4
        "all"        → L1 + L2 + L3 + L4 (default)

    persist() → Flushes data downward:
        L1 findings → L2 (vectorized for later recall)
        L3 patterns → L4 (SQLite for cross-session)

Usage:
    memory = UnifiedMemory()
    await memory.remember("arxiv.org is reliable for ML papers", type="domain_rep")
    results = await memory.recall("reliable paper sources", scope="strategic")
    await memory.persist()  # Flush hot → cold
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, TYPE_CHECKING

logger = logging.getLogger(__name__)


# =============================================================================
# TYPES
# =============================================================================

class MemoryLayer(Enum):
    """The four tiers of the Context Fabric."""
    EPHEMERAL = "L1_ephemeral"   # StateMemory
    HOT = "L2_hot"               # ThoughtMemory (ChromaDB)
    WARM = "L3_warm"             # StrategicMemory
    COLD = "L4_cold"             # CrossSessionDB (SQLite)


class ContentType(Enum):
    """Types of content that can be remembered."""
    # L1 targets
    OBSERVATION = "observation"
    URL = "url"
    ACTION = "action"
    QUERY = "query"
    
    # L2 targets
    INSIGHT = "insight"
    REASONING = "reasoning"
    THOUGHT = "thought"
    COMPARISON = "comparison"
    
    # L3 targets
    DOMAIN_REPUTATION = "domain_rep"
    SUCCESS_PATTERN = "pattern"
    
    # L4 targets
    SESSION_RESULT = "session_result"
    PERSISTENT = "persistent"
    
    # Auto-route
    AUTO = "auto"


class RecallScope(Enum):
    """Scope for memory recall operations."""
    SESSION = "session"       # L1 only
    RECENT = "recent"         # L1 + L2
    STRATEGIC = "strategic"   # L3 + L4
    ALL = "all"               # Everything


@dataclass
class MemoryEntry:
    """A single memory entry with metadata."""
    content: str
    content_type: ContentType
    layer: MemoryLayer
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    context: Dict[str, Any] = field(default_factory=dict)
    relevance: float = 0.0
    source: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "type": self.content_type.value,
            "layer": self.layer.value,
            "timestamp": self.timestamp,
            "context": self.context,
            "relevance": self.relevance,
            "source": self.source,
        }


# =============================================================================
# CONTENT TYPE → LAYER ROUTING TABLE
# =============================================================================

_TYPE_TO_LAYER = {
    ContentType.OBSERVATION: MemoryLayer.EPHEMERAL,
    ContentType.URL: MemoryLayer.EPHEMERAL,
    ContentType.ACTION: MemoryLayer.EPHEMERAL,
    ContentType.QUERY: MemoryLayer.EPHEMERAL,
    ContentType.INSIGHT: MemoryLayer.HOT,
    ContentType.REASONING: MemoryLayer.HOT,
    ContentType.THOUGHT: MemoryLayer.HOT,
    ContentType.COMPARISON: MemoryLayer.HOT,
    ContentType.DOMAIN_REPUTATION: MemoryLayer.WARM,
    ContentType.SUCCESS_PATTERN: MemoryLayer.WARM,
    ContentType.SESSION_RESULT: MemoryLayer.COLD,
    ContentType.PERSISTENT: MemoryLayer.COLD,
}


# =============================================================================
# LAZY MEMORY BACKENDS
# =============================================================================

class _LazyMemoryBackends:
    """Lazy-loads memory backends. If a backend fails to init, operations
    targeting that layer will gracefully degrade."""

    def __init__(self):
        self._state_memory = None
        self._thought_memory = None
        self._strategic_memory = None
        self._cross_session_db = None
        self._init_attempted: Dict[str, bool] = {}

    # --- L1: Ephemeral (StateMemory) ---
    @property
    def state_memory(self):
        if self._state_memory is None and not self._init_attempted.get("L1"):
            self._init_attempted["L1"] = True
            try:
                from zenith_browser.state_memory import StateMemory
                self._state_memory = StateMemory()
                logger.info("✅ L1 StateMemory initialized")
            except Exception as e:
                logger.warning(f"⚠️ L1 StateMemory unavailable: {e}")
        return self._state_memory

    # --- L2: Hot (ThoughtMemory / ChromaDB) ---
    @property
    def thought_memory(self):
        if self._thought_memory is None and not self._init_attempted.get("L2"):
            self._init_attempted["L2"] = True
            try:
                from backend.thought_memory import ThoughtMemory
                self._thought_memory = ThoughtMemory()
                logger.info("✅ L2 ThoughtMemory initialized")
            except Exception as e:
                logger.warning(f"⚠️ L2 ThoughtMemory unavailable: {e}")
        return self._thought_memory

    # --- L3: Warm (StrategicMemory) ---
    @property
    def strategic_memory(self):
        if self._strategic_memory is None and not self._init_attempted.get("L3"):
            self._init_attempted["L3"] = True
            try:
                from zenith_cortex.knowledge_grid.agentic_brain.strategic_memory import StrategicMemory
                self._strategic_memory = StrategicMemory()
                logger.info("✅ L3 StrategicMemory initialized")
            except Exception as e:
                logger.warning(f"⚠️ L3 StrategicMemory unavailable: {e}")
        return self._strategic_memory

    # --- L4: Cold (CrossSessionDB / SQLite) ---
    @property
    def cross_session_db(self):
        if self._cross_session_db is None and not self._init_attempted.get("L4"):
            self._init_attempted["L4"] = True
            try:
                from zenith_cortex.knowledge_grid.agentic_brain.cross_session_memory import CrossSessionDB
                self._cross_session_db = CrossSessionDB()
                logger.info("✅ L4 CrossSessionDB initialized")
            except Exception as e:
                logger.warning(f"⚠️ L4 CrossSessionDB unavailable: {e}")
        return self._cross_session_db

    def get_available_layers(self) -> List[MemoryLayer]:
        """Return list of layers that are currently available."""
        available = []
        if self.state_memory is not None:
            available.append(MemoryLayer.EPHEMERAL)
        if self.thought_memory is not None:
            available.append(MemoryLayer.HOT)
        if self.strategic_memory is not None:
            available.append(MemoryLayer.WARM)
        if self.cross_session_db is not None:
            available.append(MemoryLayer.COLD)
        return available


# =============================================================================
# UNIFIED MEMORY
# =============================================================================

class UnifiedMemory:
    """
    Single entry point for all memory operations.
    
    Implements the Context Fabric pattern:
    - remember() routes content to the correct memory layer
    - recall() searches across layers based on scope  
    - persist() flushes data from hot to cold storage
    """

    def __init__(self):
        self._backends = _LazyMemoryBackends()
        self._remember_count = 0
        self._recall_count = 0
        self._persist_count = 0
        logger.info("🧠 UnifiedMemory created — Context Fabric ready")

    @property
    def backends(self) -> _LazyMemoryBackends:
        """Access to lazy backend instances."""
        return self._backends

    # =========================================================================
    # REMEMBER — Store content in the appropriate layer
    # =========================================================================

    async def remember(
        self,
        content: str,
        type: str = "auto",
        context: Optional[Dict[str, Any]] = None,
        layer: Optional[str] = None,
    ) -> MemoryEntry:
        """
        Store content in the appropriate memory layer.

        Args:
            content: The content to remember
            type: Content type string (maps to ContentType enum)
                  e.g., "observation", "insight", "domain_rep", "persistent"
            context: Optional metadata dict (e.g., {"url": "...", "query": "..."})
            layer: Optional explicit layer override ("L1", "L2", "L3", "L4")

        Returns:
            MemoryEntry describing where and how the content was stored
        """
        ctx = context or {}
        self._remember_count += 1

        # Resolve content type
        try:
            content_type = ContentType(type)
        except ValueError:
            content_type = ContentType.AUTO

        # Determine target layer
        if layer:
            target_layer = self._parse_layer(layer)
        elif content_type == ContentType.AUTO:
            target_layer = self._auto_classify(content, ctx)
        else:
            target_layer = _TYPE_TO_LAYER.get(content_type, MemoryLayer.HOT)

        # Create entry
        entry = MemoryEntry(
            content=content,
            content_type=content_type,
            layer=target_layer,
            context=ctx,
            source=ctx.get("source", "unified_memory"),
        )

        # Route to backend
        try:
            await self._store_in_layer(entry)
            logger.debug(
                f"📝 Remembered [{content_type.value}] → {target_layer.value}: "
                f"{content[:80]}..."
            )
        except Exception as e:
            logger.error(f"❌ remember() failed for {target_layer.value}: {e}")
            # Try fallback — store in any available layer
            await self._fallback_store(entry)

        return entry

    async def _store_in_layer(self, entry: MemoryEntry) -> None:
        """Route entry to the correct backend."""
        layer = entry.layer

        if layer == MemoryLayer.EPHEMERAL:
            sm = self._backends.state_memory
            if sm is None:
                raise RuntimeError("L1 StateMemory not available")
            # StateMemory tracks different types
            if entry.content_type == ContentType.URL:
                sm.add_visited_url(entry.content)
            elif entry.content_type == ContentType.QUERY:
                sm.add_query(entry.content)
            elif entry.content_type == ContentType.ACTION:
                sm.add_action(entry.content, entry.context)
            else:
                sm.add_finding(entry.content, entry.context)

        elif layer == MemoryLayer.HOT:
            tm = self._backends.thought_memory
            if tm is None:
                raise RuntimeError("L2 ThoughtMemory not available")
            # ThoughtMemory uses ChromaDB vector store
            thought_type = entry.content_type.value
            if thought_type in ("insight", "reasoning", "thought", "comparison"):
                tm.store_thought(
                    thought=entry.content,
                    thought_type=thought_type,
                    metadata=entry.context,
                )
            else:
                tm.store_thought(
                    thought=entry.content,
                    thought_type="general",
                    metadata=entry.context,
                )

        elif layer == MemoryLayer.WARM:
            stm = self._backends.strategic_memory
            if stm is None:
                raise RuntimeError("L3 StrategicMemory not available")
            if entry.content_type == ContentType.DOMAIN_REPUTATION:
                domain = entry.context.get("domain", "unknown")
                success = entry.context.get("success", True)
                stm.domain_tracker.record_attempt(
                    domain=domain,
                    success=success,
                    context=entry.context,
                )
            elif entry.content_type == ContentType.SUCCESS_PATTERN:
                stm.pattern_learner.record_pattern(
                    action=entry.context.get("action", "unknown"),
                    context=entry.context,
                    success=entry.context.get("success", True),
                )

        elif layer == MemoryLayer.COLD:
            cdb = self._backends.cross_session_db
            if cdb is None:
                raise RuntimeError("L4 CrossSessionDB not available")
            if entry.content_type == ContentType.DOMAIN_REPUTATION:
                cdb.update_domain_reputation(
                    domain=entry.context.get("domain", "unknown"),
                    success=entry.context.get("success", True),
                    action_type=entry.context.get("action_type", "access"),
                    response_time=entry.context.get("response_time", 0.0),
                )
            elif entry.content_type == ContentType.SUCCESS_PATTERN:
                cdb.record_success_pattern(
                    pattern_type=entry.context.get("pattern_type", "general"),
                    context=entry.context,
                    strategy=entry.context.get("strategy", "default"),
                    success=entry.context.get("success", True),
                )
            else:
                # Generic cold storage — record as discovered pattern
                cdb.record_discovered_pattern(
                    pattern_name=entry.content_type.value,
                    pattern_data={"content": entry.content, **entry.context},
                    confidence=entry.context.get("confidence", 0.5),
                )

    async def _fallback_store(self, entry: MemoryEntry) -> None:
        """Try to store in any available layer as fallback."""
        for layer in [MemoryLayer.HOT, MemoryLayer.EPHEMERAL, MemoryLayer.COLD]:
            if layer == entry.layer:
                continue
            try:
                entry.layer = layer
                await self._store_in_layer(entry)
                logger.info(f"💾 Fallback stored in {layer.value}")
                return
            except Exception:
                continue
        logger.error("❌ All memory layers failed. Content lost.")

    # =========================================================================
    # RECALL — Search across memory layers
    # =========================================================================

    async def recall(
        self,
        query: str,
        scope: str = "all",
        limit: int = 10,
        content_type: Optional[str] = None,
    ) -> List[MemoryEntry]:
        """
        Search across memory layers based on scope.

        Args:
            query: Search query string
            scope: Which layers to search ("session", "recent", "strategic", "all")
            limit: Maximum results to return
            content_type: Optional filter by content type

        Returns:
            List of MemoryEntry objects sorted by relevance
        """
        self._recall_count += 1
        results: List[MemoryEntry] = []

        try:
            recall_scope = RecallScope(scope)
        except ValueError:
            recall_scope = RecallScope.ALL

        # Determine which layers to query
        layers_to_query = self._scope_to_layers(recall_scope)

        # Query each layer
        for layer in layers_to_query:
            try:
                layer_results = await self._recall_from_layer(query, layer, limit)
                results.extend(layer_results)
            except Exception as e:
                logger.warning(f"⚠️ recall from {layer.value} failed: {e}")

        # Filter by content type if specified
        if content_type:
            try:
                ct = ContentType(content_type)
                results = [r for r in results if r.content_type == ct]
            except ValueError:
                pass

        # Sort by relevance (highest first) and limit
        results.sort(key=lambda x: x.relevance, reverse=True)
        results = results[:limit]

        logger.debug(f"🔍 Recalled {len(results)} entries for '{query}' (scope={scope})")
        return results

    async def _recall_from_layer(
        self, query: str, layer: MemoryLayer, limit: int
    ) -> List[MemoryEntry]:
        """Query a specific memory layer."""
        entries: List[MemoryEntry] = []

        if layer == MemoryLayer.EPHEMERAL:
            sm = self._backends.state_memory
            if sm is None:
                return []
            # Search across StateMemory's tracked data
            query_lower = query.lower()

            # Check queries
            for q in getattr(sm, "queries", []):
                if query_lower in str(q).lower():
                    entries.append(MemoryEntry(
                        content=str(q),
                        content_type=ContentType.QUERY,
                        layer=MemoryLayer.EPHEMERAL,
                        relevance=0.7,
                    ))

            # Check findings
            for f in getattr(sm, "findings", []):
                finding_str = str(f)
                if query_lower in finding_str.lower():
                    entries.append(MemoryEntry(
                        content=finding_str,
                        content_type=ContentType.OBSERVATION,
                        layer=MemoryLayer.EPHEMERAL,
                        relevance=0.8,
                    ))

            # Check visited URLs
            for url in getattr(sm, "visited_urls", []):
                if query_lower in url.lower():
                    entries.append(MemoryEntry(
                        content=url,
                        content_type=ContentType.URL,
                        layer=MemoryLayer.EPHEMERAL,
                        relevance=0.5,
                    ))

        elif layer == MemoryLayer.HOT:
            tm = self._backends.thought_memory
            if tm is None:
                return []
            # ThoughtMemory uses ChromaDB similarity search
            results = tm.recall(query=query, n_results=min(limit, 10))
            for r in results:
                content = r.get("thought", r.get("content", str(r)))
                entries.append(MemoryEntry(
                    content=content,
                    content_type=ContentType.THOUGHT,
                    layer=MemoryLayer.HOT,
                    relevance=r.get("relevance", r.get("similarity", 0.7)),
                    context=r.get("metadata", {}),
                ))

        elif layer == MemoryLayer.WARM:
            stm = self._backends.strategic_memory
            if stm is None:
                return []
            # Query domain reputation
            if hasattr(stm, 'domain_tracker'):
                domain_data = stm.domain_tracker.get_all_reputations()
                for domain, rep_data in domain_data.items():
                    if query.lower() in domain.lower():
                        entries.append(MemoryEntry(
                            content=f"Domain {domain}: success_rate={rep_data.get('success_rate', 0):.2f}",
                            content_type=ContentType.DOMAIN_REPUTATION,
                            layer=MemoryLayer.WARM,
                            relevance=0.8,
                            context={"domain": domain, **rep_data},
                        ))

            # Query success patterns
            if hasattr(stm, 'pattern_learner'):
                patterns = stm.pattern_learner.get_patterns()
                for pattern in patterns:
                    pattern_str = str(pattern)
                    if query.lower() in pattern_str.lower():
                        entries.append(MemoryEntry(
                            content=pattern_str,
                            content_type=ContentType.SUCCESS_PATTERN,
                            layer=MemoryLayer.WARM,
                            relevance=0.75,
                            context=pattern if isinstance(pattern, dict) else {},
                        ))

        elif layer == MemoryLayer.COLD:
            cdb = self._backends.cross_session_db
            if cdb is None:
                return []
            # Query cold storage
            # Domain reputations
            try:
                domains = cdb.get_domain_reputations(limit=limit)
                for d in domains:
                    domain_name = d.get("domain", "")
                    if query.lower() in domain_name.lower() or query.lower() in str(d).lower():
                        entries.append(MemoryEntry(
                            content=f"[Cold] Domain {domain_name}: {d}",
                            content_type=ContentType.DOMAIN_REPUTATION,
                            layer=MemoryLayer.COLD,
                            relevance=0.7,
                            context=d,
                        ))
            except Exception:
                pass

            # Discovered patterns
            try:
                patterns = cdb.get_discovered_patterns(limit=limit)
                for p in patterns:
                    pattern_str = str(p)
                    if query.lower() in pattern_str.lower():
                        entries.append(MemoryEntry(
                            content=pattern_str,
                            content_type=ContentType.PERSISTENT,
                            layer=MemoryLayer.COLD,
                            relevance=0.6,
                            context=p if isinstance(p, dict) else {},
                        ))
            except Exception:
                pass

        return entries[:limit]

    def _scope_to_layers(self, scope: RecallScope) -> List[MemoryLayer]:
        """Map a recall scope to the layers it should query."""
        if scope == RecallScope.SESSION:
            return [MemoryLayer.EPHEMERAL]
        elif scope == RecallScope.RECENT:
            return [MemoryLayer.EPHEMERAL, MemoryLayer.HOT]
        elif scope == RecallScope.STRATEGIC:
            return [MemoryLayer.WARM, MemoryLayer.COLD]
        else:  # ALL
            return [MemoryLayer.EPHEMERAL, MemoryLayer.HOT, MemoryLayer.WARM, MemoryLayer.COLD]

    # =========================================================================
    # PERSIST — Flush hot → warm → cold
    # =========================================================================

    async def persist(self) -> Dict[str, Any]:
        """
        Flush data from hotter layers to colder layers for durability.

        Operations:
            1. L1 findings → L2 (vectorize session findings for future recall)
            2. L3 patterns → L4 (persist strategic patterns to SQLite)
            3. Trigger L4 compaction if needed

        Returns:
            Dict with operation results
        """
        self._persist_count += 1
        results = {
            "l1_to_l2": 0,
            "l3_to_l4": 0,
            "errors": [],
            "timestamp": datetime.now().isoformat(),
        }

        # --- L1 → L2: Vectorize session findings ---
        try:
            sm = self._backends.state_memory
            tm = self._backends.thought_memory
            if sm is not None and tm is not None:
                findings = getattr(sm, "findings", [])
                for finding in findings:
                    try:
                        content = finding if isinstance(finding, str) else str(finding)
                        tm.store_thought(
                            thought=content,
                            thought_type="session_finding",
                            metadata={"source": "L1_persist", "persisted_at": datetime.now().isoformat()},
                        )
                        results["l1_to_l2"] += 1
                    except Exception as e:
                        results["errors"].append(f"L1→L2: {e}")
                
                logger.info(f"💾 Persisted {results['l1_to_l2']} findings from L1 → L2")
        except Exception as e:
            results["errors"].append(f"L1→L2 batch: {e}")

        # --- L3 → L4: Persist strategic patterns ---
        try:
            stm = self._backends.strategic_memory
            cdb = self._backends.cross_session_db
            if stm is not None and cdb is not None:
                # Sync domain reputations
                if hasattr(stm, 'domain_tracker'):
                    domain_data = stm.domain_tracker.get_all_reputations()
                    for domain, rep in domain_data.items():
                        try:
                            cdb.update_domain_reputation(
                                domain=domain,
                                success=rep.get("success_rate", 0.5) > 0.5,
                                action_type="sync",
                                response_time=rep.get("avg_response_time", 0),
                            )
                            results["l3_to_l4"] += 1
                        except Exception as e:
                            results["errors"].append(f"L3→L4 domain {domain}: {e}")

                # Sync success patterns
                if hasattr(stm, 'pattern_learner'):
                    patterns = stm.pattern_learner.get_patterns()
                    for pattern in patterns:
                        try:
                            if isinstance(pattern, dict):
                                cdb.record_discovered_pattern(
                                    pattern_name=pattern.get("name", "unnamed"),
                                    pattern_data=pattern,
                                    confidence=pattern.get("confidence", 0.5),
                                )
                                results["l3_to_l4"] += 1
                        except Exception as e:
                            results["errors"].append(f"L3→L4 pattern: {e}")

                logger.info(f"💾 Persisted {results['l3_to_l4']} items from L3 → L4")
        except Exception as e:
            results["errors"].append(f"L3→L4 batch: {e}")

        if results["errors"]:
            logger.warning(f"⚠️ persist() had {len(results['errors'])} errors")
        else:
            logger.info("✅ persist() completed successfully")

        return results

    # =========================================================================
    # HELPERS
    # =========================================================================

    def _auto_classify(self, content: str, context: Dict[str, Any]) -> MemoryLayer:
        """Auto-classify content to determine which layer it belongs to."""
        content_lower = content.lower()

        # URL-like content → ephemeral
        if content.startswith("http://") or content.startswith("https://"):
            return MemoryLayer.EPHEMERAL

        # Domain-related → warm
        if any(w in content_lower for w in ["domain", "reputation", "reliability", "success rate"]):
            return MemoryLayer.WARM

        # Pattern/strategy → warm
        if any(w in content_lower for w in ["pattern", "strategy", "learned", "discovered"]):
            return MemoryLayer.WARM

        # Persistent/session → cold
        if any(w in content_lower for w in ["session result", "final", "persist", "save"]):
            return MemoryLayer.COLD

        # Default → hot (thought/insight)
        return MemoryLayer.HOT

    @staticmethod
    def _parse_layer(layer_str: str) -> MemoryLayer:
        """Parse a layer string like 'L1', 'L2', 'hot', etc."""
        layer_map = {
            "l1": MemoryLayer.EPHEMERAL,
            "l2": MemoryLayer.HOT,
            "l3": MemoryLayer.WARM,
            "l4": MemoryLayer.COLD,
            "ephemeral": MemoryLayer.EPHEMERAL,
            "hot": MemoryLayer.HOT,
            "warm": MemoryLayer.WARM,
            "cold": MemoryLayer.COLD,
        }
        return layer_map.get(layer_str.lower(), MemoryLayer.HOT)

    # =========================================================================
    # DIAGNOSTICS
    # =========================================================================

    def get_status(self) -> Dict[str, Any]:
        """Return diagnostics about memory layer availability."""
        return {
            "available_layers": [l.value for l in self._backends.get_available_layers()],
            "remember_count": self._remember_count,
            "recall_count": self._recall_count,
            "persist_count": self._persist_count,
            "backends": {
                "L1_ephemeral": self._backends.state_memory is not None,
                "L2_hot": self._backends.thought_memory is not None,
                "L3_warm": self._backends.strategic_memory is not None,
                "L4_cold": self._backends.cross_session_db is not None,
            },
        }

    def __repr__(self) -> str:
        status = self.get_status()
        available = sum(1 for v in status["backends"].values() if v)
        return (
            f"<UnifiedMemory layers={available}/4 "
            f"remembers={self._remember_count} recalls={self._recall_count}>"
        )

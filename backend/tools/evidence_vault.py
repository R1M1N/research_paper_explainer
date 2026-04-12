"""
🏛️ Evidence Vault — Unified Persistent Evidence Storage
=========================================================

Batch 5.1: Evidence Vault (Phase 5: Persistence & Reporting)

Routes ALL artifacts — PDFs, screenshots, intermediate results,
FAISS indices, mission plans, session logs, and synthesized reports —
into the unified `zenith_output/` directory with structured sub-folders.

DIRECTORY LAYOUT:
    zenith_output/
        ├── memory/
        │   ├── hot_index.faiss          # Active FAISS index
        │   └── cold_db/                 # Archival ChromaDB storage
        ├── papers/                      # Downloaded PDFs
        ├── plans/                       # Mission plans (JSON)
        ├── screenshots/                 # Browser screenshots
        ├── logs/                        # Session logs
        ├── reports/                     # Generated reports (MD/JSON/HTML)
        ├── synthesis/                   # Cross-paper synthesis results
        └── audits/                      # Graph audit results

DESIGN:
    - All paths resolve relative to a single VAULT_ROOT
    - Manifest JSON tracks every stored artifact for recovery
    - Automatic cleanup of cold artifacts older than retention_days
    - Integrated with ThoughtMemory for cross-session recall

REGISTERED ACTIONS:
    - store_evidence     → Store an artifact into the vault
    - retrieve_evidence  → Retrieve an artifact by ID or query
    - vault_status       → Get vault statistics and health
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, TYPE_CHECKING

import sys

_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from zenith_cortex.knowledge_grid.agentic_brain.core_types import (
    ExecutionResult,
)

if TYPE_CHECKING:
    from zenith_cortex.knowledge_grid.agentic_brain.mission_controller import (
        MissionController,
    )

logger = logging.getLogger(__name__)


# =============================================================================
# DEFAULT PATHS
# =============================================================================

VAULT_ROOT = _PROJECT_ROOT / "zenith_output"

VAULT_DIRS = {
    "memory":      VAULT_ROOT / "memory",
    "papers":      VAULT_ROOT / "papers",
    "plans":       VAULT_ROOT / "plans",
    "screenshots": VAULT_ROOT / "screenshots",
    "logs":        VAULT_ROOT / "logs",
    "reports":     VAULT_ROOT / "reports",
    "synthesis":   VAULT_ROOT / "synthesis",
    "audits":      VAULT_ROOT / "audits",
}


# =============================================================================
# DATA STRUCTURES
# =============================================================================

@dataclass
class EvidenceRecord:
    """A single piece of evidence stored in the vault."""
    evidence_id: str
    category: str           # "paper", "report", "synthesis", "audit", "screenshot", "plan", "log"
    filename: str
    path: str
    content_hash: str
    created_at: str
    size_bytes: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    tags: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class VaultStats:
    """Vault health and statistics."""
    total_records: int
    total_size_bytes: int
    categories: Dict[str, int]      # category → count
    oldest_record: Optional[str]
    newest_record: Optional[str]
    vault_root: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_records": self.total_records,
            "total_size_mb": round(self.total_size_bytes / (1024 * 1024), 2),
            "categories": self.categories,
            "oldest_record": self.oldest_record,
            "newest_record": self.newest_record,
            "vault_root": self.vault_root,
        }


# =============================================================================
# EVIDENCE VAULT
# =============================================================================

class EvidenceVault:
    """
    Unified persistent evidence storage manager.

    All research artifacts flow through this single entry-point:
        store()     → persist artifact to disk + index in manifest
        retrieve()  → lookup by ID, category, or tag
        list()      → paginated inventory
        status()    → overall vault health

    The manifest (manifest.json) is a lightweight index of all
    stored artifacts, enabling fast lookups without filesystem scans.
    """

    def __init__(self, vault_root: Optional[Path] = None):
        self.root = Path(vault_root) if vault_root else VAULT_ROOT
        self._dirs = {
            k: self.root / v.relative_to(VAULT_ROOT) for k, v in VAULT_DIRS.items()
        }
        self._manifest_path = self.root / "manifest.json"
        self._manifest: List[Dict[str, Any]] = []

        # Ensure directories exist
        for d in self._dirs.values():
            d.mkdir(parents=True, exist_ok=True)

        # Load existing manifest
        self._load_manifest()

        logger.info(
            f"🏛️  Evidence Vault initialized at {self.root} "
            f"({len(self._manifest)} records)"
        )

    # =========================================================================
    # MANIFEST MANAGEMENT
    # =========================================================================

    def _load_manifest(self) -> None:
        """Load manifest from disk."""
        if self._manifest_path.exists():
            try:
                with open(self._manifest_path, "r") as f:
                    self._manifest = json.load(f)
            except (json.JSONDecodeError, IOError) as e:
                logger.warning(f"Manifest corrupted, rebuilding: {e}")
                self._manifest = []
                self._rebuild_manifest()

    def _save_manifest(self) -> None:
        """Persist manifest to disk."""
        try:
            with open(self._manifest_path, "w") as f:
                json.dump(self._manifest, f, indent=2, default=str)
        except IOError as e:
            logger.error(f"Failed to save manifest: {e}")

    def _rebuild_manifest(self) -> None:
        """Scan filesystem and rebuild manifest from scratch."""
        self._manifest = []
        for category, dir_path in self._dirs.items():
            if not dir_path.exists():
                continue
            for filepath in dir_path.rglob("*"):
                if filepath.is_file() and filepath.name != "manifest.json":
                    record = EvidenceRecord(
                        evidence_id=self._generate_id(filepath.name, category),
                        category=category,
                        filename=filepath.name,
                        path=str(filepath.relative_to(self.root)),
                        content_hash=self._file_hash(filepath),
                        created_at=datetime.fromtimestamp(
                            filepath.stat().st_mtime
                        ).isoformat(),
                        size_bytes=filepath.stat().st_size,
                        metadata={"rebuilt": True},
                        tags=[category],
                    )
                    self._manifest.append(record.to_dict())

        self._save_manifest()
        logger.info(f"🔧 Manifest rebuilt: {len(self._manifest)} records")

    # =========================================================================
    # CORE OPERATIONS
    # =========================================================================

    def store(
        self,
        content: Any,
        category: str,
        filename: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
        tags: Optional[List[str]] = None,
    ) -> EvidenceRecord:
        """
        Store an artifact in the vault.

        Args:
            content:  str (text), bytes (binary), or Path (copy file)
            category: Storage category (paper, report, synthesis, etc.)
            filename: Optional filename override
            metadata: Additional metadata to associate
            tags:     Searchable tags

        Returns:
            EvidenceRecord for the stored artifact
        """
        # Resolve target directory
        target_dir = self._dirs.get(category, self.root / category)
        target_dir.mkdir(parents=True, exist_ok=True)

        # Determine filename
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        if not filename:
            filename = f"{category}_{timestamp}"

        target_path = target_dir / filename

        # Write content
        if isinstance(content, (str, bytes)):
            mode = "wb" if isinstance(content, bytes) else "w"
            encoding = None if isinstance(content, bytes) else "utf-8"
            with open(target_path, mode, encoding=encoding) as f:
                f.write(content)
        elif isinstance(content, Path):
            if content.exists():
                shutil.copy2(content, target_path)
            else:
                raise FileNotFoundError(f"Source file not found: {content}")
        else:
            # Serialize as JSON
            with open(target_path, "w", encoding="utf-8") as f:
                json.dump(content, f, indent=2, default=str)
            if not filename.endswith(".json"):
                new_path = target_path.with_suffix(".json")
                target_path.rename(new_path)
                target_path = new_path

        # Create record
        content_hash = self._file_hash(target_path)
        evidence_id = self._generate_id(filename, category)

        record = EvidenceRecord(
            evidence_id=evidence_id,
            category=category,
            filename=target_path.name,
            path=str(target_path.relative_to(self.root)),
            content_hash=content_hash,
            created_at=datetime.utcnow().isoformat(),
            size_bytes=target_path.stat().st_size,
            metadata=metadata or {},
            tags=tags or [category],
        )

        # Update manifest
        self._manifest.append(record.to_dict())
        self._save_manifest()

        logger.info(
            f"🏛️  Stored [{category}] {target_path.name} "
            f"({record.size_bytes:,} bytes)"
        )
        return record

    def store_paper(
        self,
        pdf_path: Path,
        paper_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> EvidenceRecord:
        """Convenience: store a downloaded PDF."""
        return self.store(
            content=pdf_path,
            category="papers",
            filename=f"{paper_id}.pdf",
            metadata={"paper_id": paper_id, **(metadata or {})},
            tags=["paper", "pdf", paper_id],
        )

    def store_report(
        self,
        report_content: str,
        report_name: str,
        format: str = "md",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> EvidenceRecord:
        """Convenience: store a generated report."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{report_name}_{timestamp}.{format}"
        return self.store(
            content=report_content,
            category="reports",
            filename=filename,
            metadata={"report_name": report_name, "format": format, **(metadata or {})},
            tags=["report", format, report_name],
        )

    def store_synthesis(
        self,
        synthesis_data: Dict[str, Any],
        topic: str,
    ) -> EvidenceRecord:
        """Convenience: store a judicial synthesis result."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        safe_topic = "".join(
            c if c.isalnum() or c in " -_" else "_" for c in topic[:40]
        ).strip().replace(" ", "_")
        return self.store(
            content=synthesis_data,
            category="synthesis",
            filename=f"synthesis_{safe_topic}_{timestamp}.json",
            metadata={"topic": topic},
            tags=["synthesis", "judicial", safe_topic],
        )

    def store_audit(
        self,
        audit_data: Dict[str, Any],
        topic: str,
    ) -> EvidenceRecord:
        """Convenience: store a graph audit result."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        safe_topic = "".join(
            c if c.isalnum() or c in " -_" else "_" for c in topic[:40]
        ).strip().replace(" ", "_")
        return self.store(
            content=audit_data,
            category="audits",
            filename=f"audit_{safe_topic}_{timestamp}.json",
            metadata={"topic": topic},
            tags=["audit", "graph", safe_topic],
        )

    def store_plan(
        self,
        plan_data: Dict[str, Any],
        mission_id: str,
    ) -> EvidenceRecord:
        """Convenience: store a mission plan."""
        return self.store(
            content=plan_data,
            category="plans",
            filename=f"plan_{mission_id}.json",
            metadata={"mission_id": mission_id},
            tags=["plan", "mission", mission_id],
        )

    def store_log(
        self,
        log_content: str,
        session_id: str,
    ) -> EvidenceRecord:
        """Convenience: store a session log."""
        return self.store(
            content=log_content,
            category="logs",
            filename=f"log_{session_id}.txt",
            metadata={"session_id": session_id},
            tags=["log", "session", session_id],
        )

    # =========================================================================
    # RETRIEVAL
    # =========================================================================

    def retrieve_by_id(
        self, evidence_id: str
    ) -> Optional[Dict[str, Any]]:
        """Retrieve a record by its evidence ID."""
        for record in self._manifest:
            if record.get("evidence_id") == evidence_id:
                return record
        return None

    def is_stored(self, identifier: str, search_type: str = "filename") -> bool:
        """
        Check if a piece of evidence is already in the vault.
        
        Args:
            identifier: The string to search for (ID, filename, or paper_id)
            search_type: "id", "filename", or "paper_id"
        """
        for record in self._manifest:
            if search_type == "id" and record.get("evidence_id") == identifier:
                return True
            if search_type == "filename" and identifier in record.get("filename", ""):
                return True
            if search_type == "paper_id" and record.get("metadata", {}).get("arxiv_id") == identifier:
                return True
        return False

    def retrieve_by_category(
        self,
        category: str,
        limit: int = 50,
        newest_first: bool = True,
    ) -> List[Dict[str, Any]]:
        """List records by category."""
        results = [
            r for r in self._manifest
            if r.get("category") == category
        ]
        results.sort(
            key=lambda r: r.get("created_at", ""),
            reverse=newest_first,
        )
        return results[:limit]

    def retrieve_by_tags(
        self,
        tags: List[str],
        match_all: bool = False,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """Search records by tags."""
        results = []
        for record in self._manifest:
            record_tags = set(record.get("tags", []))
            tag_set = set(tags)
            if match_all:
                if tag_set.issubset(record_tags):
                    results.append(record)
            else:
                if tag_set & record_tags:
                    results.append(record)

        results.sort(
            key=lambda r: r.get("created_at", ""),
            reverse=True,
        )
        return results[:limit]

    def read_artifact(
        self, evidence_id: str
    ) -> Optional[Any]:
        """Read the actual content of a stored artifact."""
        record = self.retrieve_by_id(evidence_id)
        if not record:
            return None

        filepath = self.root / record["path"]
        if not filepath.exists():
            logger.warning(f"Artifact file missing: {filepath}")
            return None

        # Auto-detect format
        if filepath.suffix == ".json":
            with open(filepath, "r") as f:
                return json.load(f)
        elif filepath.suffix in (".md", ".txt", ".log"):
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()
        else:
            with open(filepath, "rb") as f:
                return f.read()

    # =========================================================================
    # VAULT HEALTH
    # =========================================================================

    def status(self) -> VaultStats:
        """Get vault statistics."""
        categories: Dict[str, int] = {}
        total_size = 0
        oldest = None
        newest = None

        for record in self._manifest:
            cat = record.get("category", "unknown")
            categories[cat] = categories.get(cat, 0) + 1
            total_size += record.get("size_bytes", 0)

            created = record.get("created_at", "")
            if oldest is None or created < oldest:
                oldest = created
            if newest is None or created > newest:
                newest = created

        return VaultStats(
            total_records=len(self._manifest),
            total_size_bytes=total_size,
            categories=categories,
            oldest_record=oldest,
            newest_record=newest,
            vault_root=str(self.root),
        )

    def cleanup_old(
        self,
        retention_days: int = 30,
        categories: Optional[List[str]] = None,
        dry_run: bool = True,
    ) -> Dict[str, Any]:
        """
        Remove artifacts older than retention_days.

        Args:
            retention_days: Age threshold in days
            categories: Limit cleanup to specific categories (None = all)
            dry_run: If True, report what would be removed without deleting

        Returns:
            Summary of cleanup actions
        """
        cutoff = datetime.utcnow() - timedelta(days=retention_days)
        cutoff_str = cutoff.isoformat()

        to_remove = []
        for i, record in enumerate(self._manifest):
            cat = record.get("category", "")
            if categories and cat not in categories:
                continue
            if record.get("created_at", "") < cutoff_str:
                to_remove.append(i)

        removed = []
        if not dry_run:
            for idx in reversed(to_remove):
                record = self._manifest.pop(idx)
                filepath = self.root / record["path"]
                if filepath.exists():
                    filepath.unlink()
                removed.append(record.get("filename"))
            self._save_manifest()

        return {
            "dry_run": dry_run,
            "retention_days": retention_days,
            "records_matched": len(to_remove),
            "records_removed": len(removed),
            "removed_files": removed[:20],
        }

    # =========================================================================
    # HELPERS
    # =========================================================================

    @staticmethod
    def _file_hash(filepath: Path) -> str:
        """Compute SHA-256 of a file (first 64KB for speed)."""
        h = hashlib.sha256()
        try:
            with open(filepath, "rb") as f:
                h.update(f.read(65536))
        except IOError:
            return "hash_error"
        return h.hexdigest()[:12]

    @staticmethod
    def _generate_id(filename: str, category: str) -> str:
        """Generate a deterministic evidence ID."""
        raw = f"{category}:{filename}:{time.time()}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]


# =============================================================================
# RESULT HELPER
# =============================================================================

def _make_result(
    action_name: str,
    success: bool,
    result: Any = None,
    error: Optional[str] = None,
    confidence: float = 0.0,
    quality_score: float = 0.0,
    execution_time: float = 0.0,
) -> ExecutionResult:
    return ExecutionResult(
        node_id="",
        action_name=action_name,
        success=success,
        result=result,
        error=error,
        confidence=confidence,
        quality_score=quality_score,
        execution_time_seconds=execution_time,
        reward=1.0 if success else 0.0,
    )


# =============================================================================
# ACTION REGISTRATION
# =============================================================================

def register_evidence_vault_actions(
    bridge,
    controller: "MissionController",
) -> List[str]:
    """
    Register evidence vault actions into the MissionController.

    Actions:
        - store_evidence    → Store an artifact in the vault
        - retrieve_evidence → Retrieve artifact(s) by ID, category, or tags
        - vault_status      → Get vault statistics and health
    """
    registered = []
    vault = EvidenceVault()

    # -----------------------------------------------------------------
    # ACTION: store_evidence
    # -----------------------------------------------------------------
    async def store_evidence(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Store an artifact in the vault.
        Params: {content: ..., category: "report"|"paper"|...,
                 filename: "...", metadata: {...}, tags: [...]}
        """
        t0 = time.time()
        try:
            content = params.get("content", "")
            category = params.get("category", "reports")
            filename = params.get("filename")
            metadata = params.get("metadata", {})
            tags = params.get("tags", [])

            # Handle file paths
            if isinstance(content, str) and os.path.exists(content):
                content = Path(content)

            record = vault.store(
                content=content,
                category=category,
                filename=filename,
                metadata=metadata,
                tags=tags,
            )

            return _make_result(
                action_name,
                success=True,
                result=record.to_dict(),
                confidence=0.95,
                quality_score=0.9,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Store evidence failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="store_evidence",
        action=store_evidence,
        description=(
            "Store a research artifact (PDF, report, synthesis result, "
            "audit, screenshot, plan, or log) into the Evidence Vault "
            "with metadata and tags for retrieval."
        ),
        estimated_time=1.0,
        success_probability=0.95,
    )
    registered.append("store_evidence")

    # -----------------------------------------------------------------
    # ACTION: retrieve_evidence
    # -----------------------------------------------------------------
    async def retrieve_evidence(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """
        Retrieve evidence from the vault.
        Params: {evidence_id: "...", category: "...", tags: [...], limit: 20}
        """
        t0 = time.time()
        try:
            eid = params.get("evidence_id")
            category = params.get("category")
            tags = params.get("tags", [])
            limit = params.get("limit", 20)

            results = []

            if eid:
                record = vault.retrieve_by_id(eid)
                if record:
                    results = [record]
            elif category:
                results = vault.retrieve_by_category(category, limit=limit)
            elif tags:
                results = vault.retrieve_by_tags(tags, limit=limit)
            else:
                # Return recent records across all categories
                results = sorted(
                    vault._manifest,
                    key=lambda r: r.get("created_at", ""),
                    reverse=True,
                )[:limit]

            return _make_result(
                action_name,
                success=True,
                result={
                    "records_found": len(results),
                    "records": results,
                },
                confidence=0.9,
                quality_score=0.85,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Retrieve evidence failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="retrieve_evidence",
        action=retrieve_evidence,
        description=(
            "Retrieve stored evidence from the vault by ID, category, "
            "or tags. Returns matching records with metadata."
        ),
        estimated_time=0.5,
        success_probability=0.95,
    )
    registered.append("retrieve_evidence")

    # -----------------------------------------------------------------
    # ACTION: vault_status
    # -----------------------------------------------------------------
    async def vault_status(
        action_name: str, params: Dict[str, Any]
    ) -> ExecutionResult:
        """Get vault statistics and health."""
        t0 = time.time()
        try:
            stats = vault.status()
            return _make_result(
                action_name,
                success=True,
                result=stats.to_dict(),
                confidence=0.95,
                quality_score=0.9,
                execution_time=time.time() - t0,
            )
        except Exception as e:
            return _make_result(
                action_name, False,
                error=f"Vault status failed: {e}",
                execution_time=time.time() - t0,
            )

    controller.register_action(
        name="vault_status",
        action=vault_status,
        description=(
            "Get Evidence Vault statistics: total records, size, "
            "category breakdown, and age range."
        ),
        estimated_time=0.2,
        success_probability=0.99,
    )
    registered.append("vault_status")

    logger.info(
        f"🏛️  Evidence Vault: Registered {len(registered)} actions: {registered}"
    )
    return registered

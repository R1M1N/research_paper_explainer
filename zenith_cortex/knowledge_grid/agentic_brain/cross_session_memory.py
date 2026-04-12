"""
🗄️ Cross-Session Domain Learning
=================================

SQLite-backed persistent memory for cross-session learning.
Maintains domain knowledge, patterns, and utility scores across restarts.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
import threading

logger = logging.getLogger(__name__)


# =============================================================================
# DATABASE SCHEMA
# =============================================================================

SCHEMA_VERSION = 1

CREATE_TABLES_SQL = """
-- Domain reputation tracking
CREATE TABLE IF NOT EXISTS domain_reputation (
    domain TEXT PRIMARY KEY,
    total_requests INTEGER DEFAULT 0,
    successful_requests INTEGER DEFAULT 0,
    failed_requests INTEGER DEFAULT 0,
    average_relevance REAL DEFAULT 0.0,
    average_response_time_ms REAL DEFAULT 0.0,
    consecutive_failures INTEGER DEFAULT 0,
    last_success TIMESTAMP,
    last_failure TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Success patterns
CREATE TABLE IF NOT EXISTS success_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_key TEXT UNIQUE,
    intent_type TEXT,
    objective_pattern TEXT,
    recommended_sources TEXT,  -- JSON array
    recommended_strategy TEXT,
    decomposition_template TEXT,
    times_used INTEGER DEFAULT 0,
    times_succeeded INTEGER DEFAULT 0,
    average_completion_time REAL DEFAULT 0.0,
    utility_score REAL DEFAULT 0.5,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Failure patterns
CREATE TABLE IF NOT EXISTS failure_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_key TEXT UNIQUE,
    failure_type TEXT,
    trigger_actions TEXT,  -- JSON array
    trigger_domains TEXT,  -- JSON array
    conditions TEXT,  -- JSON object
    occurrences INTEGER DEFAULT 0,
    recoveries INTEGER DEFAULT 0,
    best_recovery_strategy TEXT,
    avoidance_strategy TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Discovered patterns (for SF-Cycle synthesis)
CREATE TABLE IF NOT EXISTS discovered_patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pattern_type TEXT,  -- 'technique', 'architecture', 'algorithm', 'api_pattern'
    name TEXT,
    description TEXT,
    source_domain TEXT,
    source_urls TEXT,  -- JSON array
    extracted_features TEXT,  -- JSON object
    code_snippets TEXT,  -- JSON array
    utility_score REAL DEFAULT 0.5,
    synthesis_status TEXT DEFAULT 'pending',  -- 'pending', 'queued', 'synthesized', 'rejected'
    feature_spec_id TEXT,  -- Link to generated feature spec
    occurrences INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Utility scoring history
CREATE TABLE IF NOT EXISTS utility_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT,  -- 'domain', 'pattern', 'strategy'
    entity_id TEXT,
    utility_score REAL,
    factors TEXT,  -- JSON object with scoring factors
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Schema version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER PRIMARY KEY
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_patterns_intent ON success_patterns(intent_type);
CREATE INDEX IF NOT EXISTS idx_patterns_utility ON success_patterns(utility_score DESC);
CREATE INDEX IF NOT EXISTS idx_discovered_status ON discovered_patterns(synthesis_status);
CREATE INDEX IF NOT EXISTS idx_discovered_utility ON discovered_patterns(utility_score DESC);
"""


# =============================================================================
# CROSS-SESSION DATABASE
# =============================================================================

class CrossSessionDB:
    """SQLite-backed persistent storage for cross-session learning."""
    
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self._local = threading.local()
        self._init_db()
    
    @property
    def conn(self) -> sqlite3.Connection:
        """Get thread-local connection."""
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(
                str(self.db_path),
                check_same_thread=False
            )
            self._local.conn.row_factory = sqlite3.Row
        return self._local.conn
    
    def _init_db(self):
        """Initialize database schema."""
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        
        cursor = self.conn.cursor()
        cursor.executescript(CREATE_TABLES_SQL)
        
        # Check/update schema version
        cursor.execute("SELECT version FROM schema_version LIMIT 1")
        row = cursor.fetchone()
        if not row:
            cursor.execute("INSERT INTO schema_version (version) VALUES (?)", 
                          (SCHEMA_VERSION,))
        
        self.conn.commit()
        logger.info(f"Cross-session DB initialized at {self.db_path}")
    
    def close(self):
        """Close all connections."""
        if hasattr(self._local, 'conn') and self._local.conn:
            self._local.conn.close()
            self._local.conn = None


# =============================================================================
# DOMAIN LEARNING STORE
# =============================================================================

class DomainLearningStore:
    """Persistent domain reputation and learning."""
    
    def __init__(self, db: CrossSessionDB):
        self.db = db
    
    def update_domain(
        self,
        domain: str,
        success: bool,
        response_time_ms: float,
        relevance_score: float = 0.0,
    ):
        """Update domain statistics."""
        cursor = self.db.conn.cursor()
        now = datetime.utcnow().isoformat()
        
        # Check if exists
        cursor.execute(
            "SELECT * FROM domain_reputation WHERE domain = ?",
            (domain,)
        )
        row = cursor.fetchone()
        
        if row:
            # Update existing
            new_total = row['total_requests'] + 1
            new_success = row['successful_requests'] + (1 if success else 0)
            new_failed = row['failed_requests'] + (0 if success else 1)
            
            # Exponential moving average (decay=0.95)
            alpha = 0.05
            new_relevance = row['average_relevance'] * 0.95 + relevance_score * alpha
            new_response = row['average_response_time_ms'] * 0.95 + response_time_ms * alpha
            
            consecutive = 0 if success else row['consecutive_failures'] + 1
            
            cursor.execute("""
                UPDATE domain_reputation SET
                    total_requests = ?,
                    successful_requests = ?,
                    failed_requests = ?,
                    average_relevance = ?,
                    average_response_time_ms = ?,
                    consecutive_failures = ?,
                    last_success = CASE WHEN ? THEN ? ELSE last_success END,
                    last_failure = CASE WHEN ? THEN last_failure ELSE ? END,
                    updated_at = ?
                WHERE domain = ?
            """, (new_total, new_success, new_failed, new_relevance, new_response,
                  consecutive, success, now, success, now, now, domain))
        else:
            # Insert new
            cursor.execute("""
                INSERT INTO domain_reputation 
                (domain, total_requests, successful_requests, failed_requests,
                 average_relevance, average_response_time_ms, consecutive_failures,
                 last_success, last_failure)
                VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?)
            """, (domain, 1 if success else 0, 0 if success else 1,
                  relevance_score, response_time_ms, 0 if success else 1,
                  now if success else None, None if success else now))
        
        self.db.conn.commit()
    
    def get_domain_stats(self, domain: str) -> Optional[Dict[str, Any]]:
        """Get domain statistics."""
        cursor = self.db.conn.cursor()
        cursor.execute("SELECT * FROM domain_reputation WHERE domain = ?", (domain,))
        row = cursor.fetchone()
        return dict(row) if row else None
    
    def get_ranked_domains(
        self, 
        min_requests: int = 5,
        limit: int = 50,
    ) -> List[Tuple[str, float]]:
        """Get domains ranked by reliability."""
        cursor = self.db.conn.cursor()
        cursor.execute("""
            SELECT domain,
                   CAST(successful_requests AS REAL) / NULLIF(total_requests, 0) as success_rate,
                   average_relevance
            FROM domain_reputation
            WHERE total_requests >= ?
            ORDER BY success_rate DESC, average_relevance DESC
            LIMIT ?
        """, (min_requests, limit))
        
        return [(row['domain'], row['success_rate'] or 0.0) for row in cursor.fetchall()]
    
    def get_healthy_domains(self, max_failures: int = 3) -> List[str]:
        """Get domains with acceptable failure rates."""
        cursor = self.db.conn.cursor()
        cursor.execute("""
            SELECT domain FROM domain_reputation
            WHERE consecutive_failures < ?
            ORDER BY successful_requests DESC
        """, (max_failures,))
        return [row['domain'] for row in cursor.fetchall()]


# =============================================================================
# PATTERN RECOGNITION STORE
# =============================================================================

class PatternRecognitionStore:
    """Persistent pattern storage and recognition."""
    
    def __init__(self, db: CrossSessionDB):
        self.db = db
    
    def store_success_pattern(
        self,
        pattern_key: str,
        intent_type: str,
        objective_pattern: str,
        sources: List[str],
        strategy: str,
        completion_time: float,
        template: Optional[str] = None,
    ):
        """Store or update a success pattern."""
        cursor = self.db.conn.cursor()
        now = datetime.utcnow().isoformat()
        
        cursor.execute(
            "SELECT * FROM success_patterns WHERE pattern_key = ?",
            (pattern_key,)
        )
        row = cursor.fetchone()
        
        if row:
            # Update
            times_used = row['times_used'] + 1
            times_succeeded = row['times_succeeded'] + 1
            avg_time = ((row['average_completion_time'] * (times_succeeded - 1) + 
                        completion_time) / times_succeeded)
            
            # Merge sources
            existing_sources = json.loads(row['recommended_sources'] or '[]')
            all_sources = list(set(existing_sources + sources))
            
            # Update utility score
            success_rate = times_succeeded / times_used
            utility = self._compute_utility(success_rate, avg_time, times_used)
            
            cursor.execute("""
                UPDATE success_patterns SET
                    recommended_sources = ?,
                    times_used = ?,
                    times_succeeded = ?,
                    average_completion_time = ?,
                    utility_score = ?,
                    updated_at = ?
                WHERE pattern_key = ?
            """, (json.dumps(all_sources), times_used, times_succeeded,
                  avg_time, utility, now, pattern_key))
        else:
            # Insert
            utility = self._compute_utility(1.0, completion_time, 1)
            cursor.execute("""
                INSERT INTO success_patterns
                (pattern_key, intent_type, objective_pattern, recommended_sources,
                 recommended_strategy, decomposition_template, times_used,
                 times_succeeded, average_completion_time, utility_score)
                VALUES (?, ?, ?, ?, ?, ?, 1, 1, ?, ?)
            """, (pattern_key, intent_type, objective_pattern, json.dumps(sources),
                  strategy, template, completion_time, utility))
        
        self.db.conn.commit()
    
    def find_matching_patterns(
        self,
        intent_type: str,
        keywords: List[str],
        limit: int = 5,
    ) -> List[Dict[str, Any]]:
        """Find patterns matching intent and keywords."""
        cursor = self.db.conn.cursor()
        
        # Build keyword match query
        keyword_conditions = " OR ".join(
            ["objective_pattern LIKE ?" for _ in keywords]
        )
        keyword_params = [f"%{kw}%" for kw in keywords]
        
        query = f"""
            SELECT *, 
                   CAST(times_succeeded AS REAL) / NULLIF(times_used, 0) as success_rate
            FROM success_patterns
            WHERE intent_type = ? AND ({keyword_conditions})
            ORDER BY utility_score DESC, success_rate DESC
            LIMIT ?
        """
        
        cursor.execute(query, [intent_type] + keyword_params + [limit])
        
        results = []
        for row in cursor.fetchall():
            result = dict(row)
            result['recommended_sources'] = json.loads(
                result['recommended_sources'] or '[]'
            )
            results.append(result)
        
        return results
    
    def get_top_patterns(
        self,
        intent_type: Optional[str] = None,
        limit: int = 10,
    ) -> List[Dict[str, Any]]:
        """Get top patterns by utility score."""
        cursor = self.db.conn.cursor()
        
        if intent_type:
            cursor.execute("""
                SELECT * FROM success_patterns
                WHERE intent_type = ?
                ORDER BY utility_score DESC
                LIMIT ?
            """, (intent_type, limit))
        else:
            cursor.execute("""
                SELECT * FROM success_patterns
                ORDER BY utility_score DESC
                LIMIT ?
            """, (limit,))
        
        return [dict(row) for row in cursor.fetchall()]
    
    def _compute_utility(
        self,
        success_rate: float,
        avg_time: float,
        usage_count: int,
    ) -> float:
        """Compute utility score for a pattern."""
        # Normalize time (assuming 60s is baseline)
        time_factor = min(60.0 / max(avg_time, 1.0), 2.0)
        
        # Usage confidence (more usage = more confidence)
        confidence = min(usage_count / 10.0, 1.0)
        
        # Combined utility
        return (success_rate * 0.5 + time_factor * 0.2 + confidence * 0.3)

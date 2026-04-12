"""
💾 Paper Store
==============

Persistent storage for harvested papers with SQLite backend.

Features:
- SQLite for metadata storage
- File-based PDF storage
- Full-text search
- Deduplication
- Version tracking
- Export/Import
"""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Iterator

from ..types import Paper, PaperMetadata, Author, PaperStatus, SourceType

logger = logging.getLogger(__name__)


class PaperStore:
    """
    Persistent storage for harvested papers.
    
    Uses SQLite for metadata and file system for PDFs.
    Supports full-text search, deduplication, and version tracking.
    
    Usage:
        store = PaperStore("/path/to/store")
        
        # Add a paper
        store.add_paper(paper)
        
        # Get paper by ID
        paper = store.get_paper("paper_id")
        
        # Search papers
        papers = store.search("transformer attention")
        
        # List recent papers
        papers = store.list_recent(days=7)
    """
    
    SCHEMA = """
    CREATE TABLE IF NOT EXISTS papers (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        abstract TEXT,
        authors TEXT,  -- JSON array
        metadata TEXT,  -- JSON object
        full_text TEXT,
        status TEXT DEFAULT 'discovered',
        harvested_at TEXT,
        last_updated TEXT,
        pdf_path TEXT,
        embedding TEXT,  -- JSON array for vector
        summary TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    
    CREATE TABLE IF NOT EXISTS authors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        normalized_name TEXT,
        semantic_scholar_id TEXT,
        orcid TEXT,
        affiliation TEXT,
        UNIQUE(normalized_name, affiliation)
    );
    
    CREATE TABLE IF NOT EXISTS paper_authors (
        paper_id TEXT,
        author_id INTEGER,
        position INTEGER,
        PRIMARY KEY (paper_id, author_id),
        FOREIGN KEY (paper_id) REFERENCES papers(id),
        FOREIGN KEY (author_id) REFERENCES authors(id)
    );
    
    CREATE TABLE IF NOT EXISTS citations (
        citing_paper_id TEXT,
        cited_paper_id TEXT,
        is_influential INTEGER DEFAULT 0,
        context TEXT,
        PRIMARY KEY (citing_paper_id, cited_paper_id),
        FOREIGN KEY (citing_paper_id) REFERENCES papers(id),
        FOREIGN KEY (cited_paper_id) REFERENCES papers(id)
    );
    
    CREATE INDEX IF NOT EXISTS idx_papers_status ON papers(status);
    CREATE INDEX IF NOT EXISTS idx_papers_harvested ON papers(harvested_at);
    CREATE INDEX IF NOT EXISTS idx_authors_name ON authors(normalized_name);
    
    -- Full-text search
    CREATE VIRTUAL TABLE IF NOT EXISTS papers_fts USING fts5(
        title, abstract, full_text,
        content='papers',
        content_rowid='rowid'
    );
    
    -- Triggers for FTS sync
    CREATE TRIGGER IF NOT EXISTS papers_ai AFTER INSERT ON papers BEGIN
        INSERT INTO papers_fts(rowid, title, abstract, full_text)
        VALUES (new.rowid, new.title, new.abstract, new.full_text);
    END;
    
    CREATE TRIGGER IF NOT EXISTS papers_ad AFTER DELETE ON papers BEGIN
        INSERT INTO papers_fts(papers_fts, rowid, title, abstract, full_text)
        VALUES ('delete', old.rowid, old.title, old.abstract, old.full_text);
    END;
    
    CREATE TRIGGER IF NOT EXISTS papers_au AFTER UPDATE ON papers BEGIN
        INSERT INTO papers_fts(papers_fts, rowid, title, abstract, full_text)
        VALUES ('delete', old.rowid, old.title, old.abstract, old.full_text);
        INSERT INTO papers_fts(rowid, title, abstract, full_text)
        VALUES (new.rowid, new.title, new.abstract, new.full_text);
    END;
    """
    
    def __init__(
        self,
        base_dir: str | Path,
        db_name: str = "papers.db",
    ):
        """
        Initialize the paper store.
        
        Args:
            base_dir: Base directory for storage
            db_name: Database filename
        """
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        self.db_path = self.base_dir / db_name
        self.pdf_dir = self.base_dir / "pdfs"
        self.pdf_dir.mkdir(exist_ok=True)
        
        self._init_db()
    
    def _init_db(self):
        """Initialize the database schema."""
        with self._get_connection() as conn:
            conn.executescript(self.SCHEMA)
    
    @contextmanager
    def _get_connection(self) -> Iterator[sqlite3.Connection]:
        """Get a database connection."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
    
    def add_paper(
        self,
        paper: Paper,
        update_existing: bool = True,
    ) -> bool:
        """
        Add a paper to the store.
        
        Args:
            paper: Paper to add
            update_existing: Update if paper already exists
            
        Returns:
            True if added/updated, False if skipped
        """
        with self._get_connection() as conn:
            # Check if exists
            existing = conn.execute(
                "SELECT id, status FROM papers WHERE id = ?",
                (paper.id,)
            ).fetchone()
            
            if existing and not update_existing:
                return False
            
            # Prepare data
            authors_json = json.dumps([
                {
                    "name": a.name,
                    "affiliation": a.affiliation,
                    "orcid": a.orcid,
                    "semantic_scholar_id": a.semantic_scholar_id,
                }
                for a in paper.authors
            ])
            
            metadata_json = json.dumps(
                paper.metadata.dict() if hasattr(paper.metadata, 'dict') else {
                    "arxiv_id": paper.metadata.arxiv_id,
                    "doi": paper.metadata.doi,
                    "published_date": paper.metadata.published_date.isoformat() if paper.metadata.published_date else None,
                    "citation_count": paper.metadata.citation_count,
                    "categories": paper.metadata.categories,
                    "pdf_url": paper.metadata.pdf_url,
                    "source": paper.metadata.source.value if paper.metadata.source else None,
                    "has_code": paper.metadata.has_code,
                    "code_urls": paper.metadata.code_urls,
                }
            )
            
            embedding_json = json.dumps(paper.embedding) if paper.embedding else None
            
            if existing:
                conn.execute("""
                    UPDATE papers SET
                        title = ?,
                        abstract = ?,
                        authors = ?,
                        metadata = ?,
                        full_text = ?,
                        status = ?,
                        last_updated = ?,
                        pdf_path = ?,
                        embedding = ?,
                        summary = ?
                    WHERE id = ?
                """, (
                    paper.title,
                    paper.abstract,
                    authors_json,
                    metadata_json,
                    paper.full_text,
                    paper.status.value,
                    datetime.utcnow().isoformat(),
                    str(paper.pdf_path) if paper.pdf_path else None,
                    embedding_json,
                    paper.summary,
                    paper.id,
                ))
            else:
                conn.execute("""
                    INSERT INTO papers (
                        id, title, abstract, authors, metadata, full_text,
                        status, harvested_at, last_updated, pdf_path, embedding, summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    paper.id,
                    paper.title,
                    paper.abstract,
                    authors_json,
                    metadata_json,
                    paper.full_text,
                    paper.status.value,
                    paper.harvested_at.isoformat(),
                    datetime.utcnow().isoformat(),
                    str(paper.pdf_path) if paper.pdf_path else None,
                    embedding_json,
                    paper.summary,
                ))
        
        return True
    
    def add_papers(self, papers: List[Paper]) -> int:
        """
        Add multiple papers in a batch.
        
        Args:
            papers: Papers to add
            
        Returns:
            Number of papers added
        """
        added = 0
        for paper in papers:
            if self.add_paper(paper):
                added += 1
        return added
    
    def get_paper(self, paper_id: str) -> Optional[Paper]:
        """
        Get a paper by ID.
        
        Args:
            paper_id: Paper ID
            
        Returns:
            Paper or None if not found
        """
        with self._get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM papers WHERE id = ?",
                (paper_id,)
            ).fetchone()
            
            if not row:
                return None
            
            return self._row_to_paper(row)
    
    def get_paper_by_arxiv(self, arxiv_id: str) -> Optional[Paper]:
        """Get paper by arXiv ID."""
        with self._get_connection() as conn:
            # Search in metadata JSON
            rows = conn.execute(
                "SELECT * FROM papers WHERE metadata LIKE ?",
                (f'%"arxiv_id": "{arxiv_id}"%',)
            ).fetchall()
            
            for row in rows:
                paper = self._row_to_paper(row)
                if paper.metadata.arxiv_id == arxiv_id:
                    return paper
        return None
    
    def search(
        self,
        query: str,
        limit: int = 50,
    ) -> List[Paper]:
        """
        Full-text search for papers.
        
        Args:
            query: Search query
            limit: Maximum results
            
        Returns:
            List of matching papers
        """
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT papers.* FROM papers
                JOIN papers_fts ON papers.rowid = papers_fts.rowid
                WHERE papers_fts MATCH ?
                ORDER BY rank
                LIMIT ?
            """, (query, limit)).fetchall()
            
            return [self._row_to_paper(row) for row in rows]
    
    def list_recent(
        self,
        days: int = 7,
        limit: int = 100,
    ) -> List[Paper]:
        """
        List recently harvested papers.
        
        Args:
            days: Days to look back
            limit: Maximum results
            
        Returns:
            List of recent papers
        """
        from datetime import timedelta
        cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
        
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM papers
                WHERE harvested_at >= ?
                ORDER BY harvested_at DESC
                LIMIT ?
            """, (cutoff, limit)).fetchall()
            
            return [self._row_to_paper(row) for row in rows]
    
    def list_by_status(
        self,
        status: PaperStatus,
        limit: int = 100,
    ) -> List[Paper]:
        """List papers by status."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT * FROM papers
                WHERE status = ?
                ORDER BY harvested_at DESC
                LIMIT ?
            """, (status.value, limit)).fetchall()
            
            return [self._row_to_paper(row) for row in rows]
    
    def update_status(
        self,
        paper_id: str,
        status: PaperStatus,
    ):
        """Update paper status."""
        with self._get_connection() as conn:
            conn.execute(
                "UPDATE papers SET status = ?, last_updated = ? WHERE id = ?",
                (status.value, datetime.utcnow().isoformat(), paper_id)
            )
    
    def delete_paper(self, paper_id: str):
        """Delete a paper and its PDF."""
        paper = self.get_paper(paper_id)
        
        with self._get_connection() as conn:
            conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
            conn.execute("DELETE FROM paper_authors WHERE paper_id = ?", (paper_id,))
            conn.execute(
                "DELETE FROM citations WHERE citing_paper_id = ? OR cited_paper_id = ?",
                (paper_id, paper_id)
            )
        
        # Delete PDF
        if paper and paper.pdf_path:
            pdf_path = Path(paper.pdf_path)
            if pdf_path.exists():
                pdf_path.unlink()
    
    def count(self) -> int:
        """Get total paper count."""
        with self._get_connection() as conn:
            result = conn.execute("SELECT COUNT(*) FROM papers").fetchone()
            return result[0]
    
    def count_by_status(self) -> Dict[str, int]:
        """Get paper counts by status."""
        with self._get_connection() as conn:
            rows = conn.execute("""
                SELECT status, COUNT(*) as count FROM papers
                GROUP BY status
            """).fetchall()
            
            return {row["status"]: row["count"] for row in rows}
    
    def get_stats(self) -> Dict[str, Any]:
        """Get storage statistics."""
        with self._get_connection() as conn:
            total = conn.execute("SELECT COUNT(*) FROM papers").fetchone()[0]
            with_text = conn.execute(
                "SELECT COUNT(*) FROM papers WHERE full_text IS NOT NULL AND full_text != ''"
            ).fetchone()[0]
            with_pdf = conn.execute(
                "SELECT COUNT(*) FROM papers WHERE pdf_path IS NOT NULL"
            ).fetchone()[0]
        
        # Calculate storage size
        db_size = self.db_path.stat().st_size if self.db_path.exists() else 0
        pdf_size = sum(f.stat().st_size for f in self.pdf_dir.glob("*.pdf"))
        
        return {
            "total_papers": total,
            "with_full_text": with_text,
            "with_pdf": with_pdf,
            "status_counts": self.count_by_status(),
            "db_size_bytes": db_size,
            "pdf_size_bytes": pdf_size,
            "total_size_bytes": db_size + pdf_size,
        }
    
    def export_to_json(self, output_path: str | Path) -> int:
        """
        Export all papers to JSON.
        
        Args:
            output_path: Path to output file
            
        Returns:
            Number of papers exported
        """
        papers = []
        
        with self._get_connection() as conn:
            rows = conn.execute("SELECT * FROM papers").fetchall()
            
            for row in rows:
                paper = self._row_to_paper(row)
                papers.append({
                    "id": paper.id,
                    "title": paper.title,
                    "abstract": paper.abstract,
                    "authors": [{"name": a.name, "affiliation": a.affiliation} for a in paper.authors],
                    "metadata": {
                        "arxiv_id": paper.metadata.arxiv_id,
                        "doi": paper.metadata.doi,
                        "published_date": paper.metadata.published_date.isoformat() if paper.metadata.published_date else None,
                        "citation_count": paper.metadata.citation_count,
                        "categories": paper.metadata.categories,
                        "has_code": paper.metadata.has_code,
                    },
                    "status": paper.status.value,
                    "harvested_at": paper.harvested_at.isoformat(),
                })
        
        with open(output_path, "w") as f:
            json.dump(papers, f, indent=2)
        
        return len(papers)
    
    def get_pdf_path(self, paper_id: str) -> Path:
        """Get the PDF path for a paper."""
        return self.pdf_dir / f"{paper_id}.pdf"
    
    def _row_to_paper(self, row: sqlite3.Row) -> Paper:
        """Convert a database row to a Paper object."""
        
        # Parse authors
        authors = []
        if row["authors"]:
            for a in json.loads(row["authors"]):
                authors.append(Author(
                    name=a.get("name", ""),
                    affiliation=a.get("affiliation"),
                    orcid=a.get("orcid"),
                    semantic_scholar_id=a.get("semantic_scholar_id"),
                ))
        
        # Parse metadata
        metadata = PaperMetadata()
        if row["metadata"]:
            m = json.loads(row["metadata"])
            metadata = PaperMetadata(
                arxiv_id=m.get("arxiv_id"),
                doi=m.get("doi"),
                published_date=datetime.fromisoformat(m["published_date"]) if m.get("published_date") else None,
                citation_count=m.get("citation_count", 0),
                categories=m.get("categories", []),
                pdf_url=m.get("pdf_url"),
                source=SourceType(m["source"]) if m.get("source") else SourceType.ARXIV,
                has_code=m.get("has_code", False),
                code_urls=m.get("code_urls", []),
            )
        
        # Parse embedding
        embedding = None
        if row["embedding"]:
            embedding = json.loads(row["embedding"])
        
        return Paper(
            id=row["id"],
            title=row["title"],
            abstract=row["abstract"] or "",
            authors=authors,
            metadata=metadata,
            full_text=row["full_text"],
            status=PaperStatus(row["status"]) if row["status"] else PaperStatus.DISCOVERED,
            harvested_at=datetime.fromisoformat(row["harvested_at"]) if row["harvested_at"] else datetime.utcnow(),
            pdf_path=Path(row["pdf_path"]) if row["pdf_path"] else None,
            embedding=embedding,
            summary=row["summary"],
        )

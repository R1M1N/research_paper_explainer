"""
⚠️ DEPRECATED — Use backend.mission_bridge.MissionBridge instead.

The MissionController from zenith_cortex.knowledge_grid.agentic_brain now
serves as the top-level research orchestrator (Batch 2.1).  This module is
kept for backward compatibility but will be removed in a future version.

Deep Research Orchestrator - Multi-Agent Research Coordinator (Legacy)

Orchestrates the complete deep research workflow:
1. Research Planning (topic decomposition)
2. Web Crawling (multi-source paper discovery)
3. Paper Analysis (understand each paper)
4. Synthesis (generate literature review)

Similar to GPT-Researcher but for academic papers.
"""

import warnings as _warnings
_warnings.warn(
    "DeepResearchOrchestrator is deprecated. "
    "Use backend.mission_bridge.MissionBridge → MissionController instead.",
    DeprecationWarning,
    stacklevel=2,
)

import logging
import uuid
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .research_planner import ResearchPlannerAgent, ResearchPlan, ResearchScope
from .web_crawler import WebCrawlerAgent, SearchResult, SourceType
from .synthesis import SynthesisAgent, LiteratureReview, PaperAnalysis
from .explainer import ExplainerAgent
from ..tools.paper_fetcher import PaperFetcher
from ..document_processors import PDFProcessor, ImageExtractor
from ..models import Paper
from ..memory.cognee_manager import CogneeManager

logger = logging.getLogger(__name__)


class ResearchStatus(Enum):
    """Status of a research task"""
    PENDING = "pending"
    PLANNING = "planning"
    SEARCHING = "searching"
    DOWNLOADING = "downloading"
    ANALYZING = "analyzing"
    SYNTHESIZING = "synthesizing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ResearchProgress:
    """Progress tracking for research task"""
    status: ResearchStatus
    current_step: str
    papers_found: int = 0
    papers_analyzed: int = 0
    progress_percent: float = 0.0
    errors: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "current_step": self.current_step,
            "papers_found": self.papers_found,
            "papers_analyzed": self.papers_analyzed,
            "progress_percent": self.progress_percent,
            "errors": self.errors
        }


@dataclass
class ResearchTask:
    """A deep research task"""
    task_id: str
    topic: str
    created_at: datetime
    status: ResearchStatus
    plan: Optional[ResearchPlan] = None
    papers_found: List[SearchResult] = field(default_factory=list)
    papers_analyzed: List[PaperAnalysis] = field(default_factory=list)
    literature_review: Optional[LiteratureReview] = None
    progress: ResearchProgress = None
    
    def __post_init__(self):
        if self.progress is None:
            self.progress = ResearchProgress(
                status=self.status,
                current_step="Initializing"
            )
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "task_id": self.task_id,
            "topic": self.topic,
            "created_at": self.created_at.isoformat(),
            "status": self.status.value,
            "plan": self.plan.to_dict() if self.plan else None,
            "papers_found_count": len(self.papers_found),
            "papers_analyzed_count": len(self.papers_analyzed),
            "literature_review": self.literature_review.to_dict() if self.literature_review else None,
            "progress": self.progress.to_dict()
        }


class DeepResearchOrchestrator:
    """
    Orchestrator for multi-agent deep research workflow.
    
    Coordinates:
    - ResearchPlannerAgent: Topic decomposition
    - WebCrawlerAgent: Paper discovery
    - ExplainerAgent: Paper understanding
    - SynthesisAgent: Literature review generation
    
    Example:
        orchestrator = DeepResearchOrchestrator()
        result = orchestrator.research("attention mechanisms in transformers")
    """
    
    def __init__(
        self,
        download_dir: str = "data/downloads",
        max_papers: int = 15,
        sources: List[SourceType] = None
    ):
        self.download_dir = download_dir
        self.max_papers = max_papers
        self.sources = sources or [SourceType.ARXIV, SourceType.SEMANTIC_SCHOLAR]
        
        # Lazy-loaded agents
        self._planner: Optional[ResearchPlannerAgent] = None
        self._crawler: Optional[WebCrawlerAgent] = None
        self._synthesis: Optional[SynthesisAgent] = None
        self._explainer: Optional[ExplainerAgent] = None
        
        # Task storage
        self.tasks: Dict[str, ResearchTask] = {}
        
        # PDF processing
        self.pdf_processor = PDFProcessor()
        
        # Memory
        self._memory: Optional[CogneeManager] = None
        
        logger.info("DeepResearchOrchestrator initialized")
    
    @property
    def planner(self) -> ResearchPlannerAgent:
        if self._planner is None:
            self._planner = ResearchPlannerAgent()
        return self._planner
    
    @property
    def crawler(self) -> WebCrawlerAgent:
        if self._crawler is None:
            self._crawler = WebCrawlerAgent(download_dir=self.download_dir)
        return self._crawler
    
    @property
    def synthesis(self) -> SynthesisAgent:
        if self._synthesis is None:
            self._synthesis = SynthesisAgent()
        return self._synthesis
    
    @property
    def explainer(self) -> ExplainerAgent:
        if self._explainer is None:
            self._explainer = ExplainerAgent()
        return self._explainer
    
    @property
    def memory(self) -> CogneeManager:
        if self._memory is None:
            self._memory = CogneeManager()
        return self._memory
    
    def research(
        self,
        topic: str,
        scope: ResearchScope = ResearchScope.MEDIUM,
        max_papers: int = None,
        download_papers: bool = True
    ) -> ResearchTask:
        """
        Execute complete deep research workflow.
        
        Args:
            topic: Research topic to investigate
            scope: How broad the research should be
            max_papers: Maximum papers to analyze
            download_papers: Whether to download full PDFs
            
        Returns:
            ResearchTask with complete literature review
        """
        if max_papers is None:
            max_papers = self.max_papers
        
        task_id = str(uuid.uuid4())[:8]
        task = ResearchTask(
            task_id=task_id,
            topic=topic,
            created_at=datetime.now(),
            status=ResearchStatus.PENDING
        )
        self.tasks[task_id] = task
        
        logger.info(f"Starting deep research [{task_id}]: {topic}")
        
        try:
            # Step 1: Planning
            task.status = ResearchStatus.PLANNING
            task.progress.status = ResearchStatus.PLANNING
            task.progress.current_step = "Decomposing research topic"
            task.progress.progress_percent = 10.0
            
            plan_response = self.planner.process(topic, scope, max_papers)
            task.plan = ResearchPlan(**plan_response.metadata) if plan_response.metadata else None
            
            if not task.plan:
                raise ValueError("Failed to create research plan")
            
            logger.info(f"Created plan with {len(task.plan.search_queries)} queries")
            
            # Step 2: Distributed Search (Web + Academic)
            task.status = ResearchStatus.SEARCHING
            task.progress.status = ResearchStatus.SEARCHING
            task.progress.current_step = "Executing distributed search (Web + Academic)..."
            task.progress.progress_percent = 20.0
            
            # Use WebCrawlerAgent (which uses SearchAggregator + Academic Sources)
            # crawler.process is synchronous (runs internal loop)
            crawler_response = self.crawler.process(
                queries=task.plan.search_queries,
                max_results_per_query=5,
                max_total=max_papers
            )
            
            search_summary = crawler_response.metadata
            found_papers_data = search_summary.get("papers", [])
            logger.info(f"Crawler found {len(found_papers_data)} papers/resources.")
            
            if not found_papers_data:
                 raise ValueError("No papers found matching the query.")

            # Step 3: Adaptive Scraping & Content Extraction
            task.status = ResearchStatus.DOWNLOADING
            task.progress.status = ResearchStatus.DOWNLOADING 
            task.progress.current_step = "Adaptive Scraping & Content Extraction..."
            task.progress.progress_percent = 40.0
            
            # Initialize Adaptive Scraper
            from backend.tools.adaptive_scraper import AdaptiveScraper
            scraper = AdaptiveScraper()
            
            import asyncio
            # Use a new loop for async scraping
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            
            async def process_paper_content(p_data):
                try:
                    content = ""
                    url = p_data.get('url', '')
                    title = p_data.get('title', 'Unknown')
                    
                    # Strategy:
                    # 1. If ArXiv, prefer Abstract/Summary (PDF download is heavy, maybe skip for now unless requested)
                    # 2. If Web, use AdaptiveScraper to get full markdown
                    
                    if p_data.get('source') == 'arxiv':
                        # ArXiv content is mainly abstract
                        content = f"Title: {title}\nAbstract: {p_data.get('abstract', '')}\nURL: {url}"
                        # Optional: Download PDF if needed (handled by paper_fetcher if mapped)
                    
                    elif url:
                        # Adaptive Scrape
                        try:
                            scraped = await scraper.scrape(url)
                            content = scraped.markdown or ""
                            if not content and scraped.structured_data:
                                content = str(scraped.structured_data)
                        except Exception as scrape_err:
                            logger.warn(f"Scraping failed for {url}: {scrape_err}")
                            content = p_data.get('abstract', '') # Fallback to snippet
                    
                    if not content:
                        content = p_data.get('abstract', '')
                        
                    return {
                        "id": str(uuid.uuid4())[:8],
                        "title": title,
                        "url": url,
                        "abstract": p_data.get("abstract", "")[:3000],
                        "full_text": content[:50000], # Limit context window usage
                        "citations": p_data.get("citation_count", 0),
                        "relevance": p_data.get("relevance_score", 0.0),
                        "source": p_data.get("source", "unknown")
                    }
                except Exception as e:
                    logger.warning(f"Failed to process content for {p_data.get('url')}: {e}")
                    return None

            # Execute parallel scraping
            scrape_tasks = [process_paper_content(p) for p in found_papers_data]
            processed_papers = loop.run_until_complete(asyncio.gather(*scrape_tasks))
            loop.close()
            
            # Filter out failures
            task.papers_analyzed = [p for p in processed_papers if p]
            
            # Step 3.5: Populate Knowledge Graph (Sentient Memory)
            task.progress.current_step = "Cognifying Knowledge Graph (Building Concepts)..."
            task.progress.progress_percent = 60.0
            
            async def populate_memory():
                for p in task.papers_analyzed:
                    await self.memory.add_paper(
                        paper_id=p["id"],
                        title=p["title"],
                        content=p["full_text"],
                        metadata={"url": p["url"], "source": p.get("source")}
                    )
                # Build the graph
                await self.memory.cognify()
                
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(populate_memory())
            loop.close()
            
            # Update papers_found with processed count
            task.progress.papers_found = len(task.papers_analyzed)
            task.progress.papers_analyzed = len(task.papers_analyzed) # Ready for analysis
            
            logger.info(f"Successfully processed {len(task.papers_analyzed)} papers for analysis.")

            if not task.papers_analyzed:
                raise ValueError("No papers harvested.")

            # Step 4: Analyze (Already done by Harvester+Memory, skipping re-analysis)
            task.status = ResearchStatus.ANALYZING
            task.progress.status = ResearchStatus.ANALYZING
            task.progress.current_step = "Processing Knowledge Graph..."
            task.progress.progress_percent = 80.0
            
            logger.info(f"Prepared {len(task.papers_analyzed)} papers for synthesis")
            
            # Step 5: Synthesize into literature review
            task.status = ResearchStatus.SYNTHESIZING
            task.progress.status = ResearchStatus.SYNTHESIZING
            task.progress.current_step = "Generating literature review"
            task.progress.progress_percent = 85.0
            
            synthesis_response = self.synthesis.process(
                topic=topic,
                papers=task.papers_analyzed,
                plan=task.plan
            )
            
            if synthesis_response.metadata:
                # Extract literature review from metadata
                task.literature_review = LiteratureReview(
                    topic=topic,
                    generated_at=datetime.now(),
                    total_papers=len(task.papers_analyzed),
                    executive_summary=synthesis_response.metadata.get("executive_summary", ""),
                    themes=synthesis_response.metadata.get("themes", {}),
                    consensus_findings=synthesis_response.metadata.get("consensus_findings", []),
                    debates=synthesis_response.metadata.get("debates", []),
                    research_gaps=synthesis_response.metadata.get("research_gaps", []),
                    future_directions=synthesis_response.metadata.get("future_directions", []),
                    timeline=synthesis_response.metadata.get("timeline", []),
                    markdown_content=synthesis_response.content,
                    papers=synthesis_response.metadata.get("papers", [])
                )
            
            # Complete
            task.status = ResearchStatus.COMPLETED
            task.progress.status = ResearchStatus.COMPLETED
            task.progress.current_step = "Research completed"
            task.progress.progress_percent = 100.0
            
            logger.info(f"Deep research completed [{task_id}]")
            
        except Exception as e:
            logger.error(f"Research failed: {e}")
            task.status = ResearchStatus.FAILED
            task.progress.status = ResearchStatus.FAILED
            task.progress.current_step = f"Failed: {str(e)}"
            task.progress.errors.append(str(e))
        
        finally:
            self.cleanup()
        
        return task
    
    def get_task(self, task_id: str) -> Optional[ResearchTask]:
        """Get a research task by ID"""
        return self.tasks.get(task_id)
    
    def get_progress(self, task_id: str) -> Optional[ResearchProgress]:
        """Get progress of a research task"""
        task = self.tasks.get(task_id)
        return task.progress if task else None
    
    def list_tasks(self) -> List[Dict[str, Any]]:
        """List all research tasks"""
        return [
            {
                "task_id": t.task_id,
                "topic": t.topic,
                "status": t.status.value,
                "created_at": t.created_at.isoformat()
            }
            for t in self.tasks.values()
        ]
    
    def cleanup(self):
        """Cleanup all loaded agents"""
        if self._planner:
            self._planner.cleanup()
            self._planner = None
        
        if self._crawler:
            # No cleanup needed
            self._crawler = None
        
        if self._synthesis:
            self._synthesis.cleanup()
            self._synthesis = None
        
        if self._explainer:
            self._explainer.cleanup()
            self._explainer = None
        
        logger.info("DeepResearchOrchestrator cleaned up")

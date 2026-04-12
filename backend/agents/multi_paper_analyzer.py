"""
Multi-Paper Analysis Agent - Comparative Analysis of Multiple Papers

Features for analyzing multiple papers together:
- Compare 3+ papers simultaneously
- Generate comparative tables (methods, datasets, results)
- Identify consensus findings across papers
- Spot contradictions between papers
"""

import logging
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional, Tuple, Set
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper
from ..model_manager import ModelManager, TaskType

logger = logging.getLogger(__name__)


class ComparisonAspect(Enum):
    """Aspects to compare across papers"""
    METHODOLOGY = "methodology"
    DATASETS = "datasets"
    RESULTS = "results"
    CONTRIBUTIONS = "contributions"
    LIMITATIONS = "limitations"
    FUTURE_WORK = "future_work"


@dataclass
class PaperSummary:
    """Summary of a single paper for comparison"""
    paper_id: str
    title: str
    authors: List[str]
    year: Optional[int]
    methodology: str
    datasets: List[str]
    key_results: List[str]
    contributions: List[str]
    limitations: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "title": self.title,
            "authors": self.authors[:3],
            "year": self.year,
            "methodology": self.methodology,
            "datasets": self.datasets,
            "key_results": self.key_results,
            "contributions": self.contributions,
            "limitations": self.limitations
        }


@dataclass
class ComparisonRow:
    """A row in a comparative table"""
    aspect: str
    paper_values: Dict[str, str]  # paper_id -> value
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "aspect": self.aspect,
            "values": self.paper_values
        }


@dataclass
class ComparativeTable:
    """Comparative table across papers"""
    table_type: ComparisonAspect
    headers: List[str]  # Paper titles
    paper_ids: List[str]
    rows: List[ComparisonRow]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "table_type": self.table_type.value,
            "headers": self.headers,
            "paper_ids": self.paper_ids,
            "rows": [r.to_dict() for r in self.rows]
        }
    
    def to_markdown(self) -> str:
        """Generate markdown table"""
        lines = []
        
        # Header
        header = "| Aspect | " + " | ".join(self.headers) + " |"
        lines.append(header)
        lines.append("|" + "---|" * (len(self.headers) + 1))
        
        # Rows
        for row in self.rows:
            values = [row.paper_values.get(pid, "-") for pid in self.paper_ids]
            line = f"| {row.aspect} | " + " | ".join(values) + " |"
            lines.append(line)
        
        return "\n".join(lines)


@dataclass
class ConsensusItem:
    """A consensus finding across papers"""
    finding: str
    paper_ids: List[str]
    confidence: float  # 0-1, how strong the consensus is
    evidence: List[str]  # Supporting quotes/statements
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "finding": self.finding,
            "paper_ids": self.paper_ids,
            "paper_count": len(self.paper_ids),
            "confidence": self.confidence,
            "evidence": self.evidence[:3]
        }


@dataclass
class Contradiction:
    """A contradiction between papers"""
    topic: str
    paper1_id: str
    paper1_claim: str
    paper2_id: str
    paper2_claim: str
    severity: str  # "minor", "moderate", "major"
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "topic": self.topic,
            "paper1_id": self.paper1_id,
            "paper1_claim": self.paper1_claim,
            "paper2_id": self.paper2_id,
            "paper2_claim": self.paper2_claim,
            "severity": self.severity
        }


@dataclass
class MultiPaperAnalysis:
    """Complete multi-paper analysis result"""
    paper_count: int
    paper_summaries: List[PaperSummary]
    comparative_tables: List[ComparativeTable]
    consensus_findings: List[ConsensusItem]
    contradictions: List[Contradiction]
    overall_summary: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_count": self.paper_count,
            "paper_summaries": [s.to_dict() for s in self.paper_summaries],
            "comparative_tables": [t.to_dict() for t in self.comparative_tables],
            "consensus_findings": [c.to_dict() for c in self.consensus_findings],
            "contradictions": [c.to_dict() for c in self.contradictions],
            "overall_summary": self.overall_summary
        }


class MultiPaperAnalyzerAgent(BaseAgent):
    """
    Agent for analyzing and comparing multiple papers.
    
    Features:
    - Compare 3+ papers simultaneously
    - Generate comparative tables
    - Identify consensus findings
    - Spot contradictions
    """
    
    def __init__(self):
        super().__init__(name="MultiPaperAnalyzerAgent")
        self.model_manager = ModelManager()
    
    def analyze_papers(
        self,
        papers: List[Paper],
        aspects: List[ComparisonAspect] = None
    ) -> MultiPaperAnalysis:
        """
        Perform comprehensive multi-paper analysis.
        
        Args:
            papers: List of Paper objects (3+)
            aspects: Which aspects to compare
            
        Returns:
            MultiPaperAnalysis with tables, consensus, contradictions
        """
        if len(papers) < 2:
            raise ValueError("Need at least 2 papers for comparison")
        
        if aspects is None:
            aspects = [ComparisonAspect.METHODOLOGY, ComparisonAspect.DATASETS, 
                       ComparisonAspect.RESULTS, ComparisonAspect.CONTRIBUTIONS]
        
        logger.info(f"Analyzing {len(papers)} papers")
        
        # Step 1: Summarize each paper
        summaries = [self._summarize_paper(paper) for paper in papers]
        
        # Step 2: Generate comparative tables
        tables = [self._generate_table(summaries, aspect) for aspect in aspects]
        
        # Step 3: Find consensus
        consensus = self._find_consensus(summaries)
        
        # Step 4: Spot contradictions
        contradictions = self._find_contradictions(summaries)
        
        # Step 5: Generate overall summary
        overall = self._generate_overall_summary(summaries, consensus, contradictions)
        
        return MultiPaperAnalysis(
            paper_count=len(papers),
            paper_summaries=summaries,
            comparative_tables=tables,
            consensus_findings=consensus,
            contradictions=contradictions,
            overall_summary=overall
        )
    
    def _summarize_paper(self, paper: Paper) -> PaperSummary:
        """Summarize a single paper for comparison"""
        text = self._get_paper_text(paper)
        
        # Try to extract structured information
        methodology = self._extract_methodology(text, paper.title)
        datasets = self._extract_datasets(text)
        results = self._extract_results(text)
        contributions = self._extract_contributions(text)
        limitations = self._extract_limitations(text)
        
        return PaperSummary(
            paper_id=paper.id,
            title=paper.title,
            authors=paper.authors if hasattr(paper, 'authors') else [],
            year=paper.publication_date.year if hasattr(paper, 'publication_date') and paper.publication_date else None,
            methodology=methodology,
            datasets=datasets,
            key_results=results,
            contributions=contributions,
            limitations=limitations
        )
    
    def _get_paper_text(self, paper: Paper) -> str:
        """Get paper text for analysis"""
        if hasattr(paper, 'text') and paper.text:
            return paper.text
        return paper.abstract or paper.title
    
    def _extract_methodology(self, text: str, title: str) -> str:
        """Extract methodology description"""
        # Look for methodology section
        text_lower = text.lower()
        
        # Common method keywords
        methods = []
        method_keywords = [
            'transformer', 'attention', 'cnn', 'rnn', 'lstm', 'bert', 'gpt',
            'encoder-decoder', 'self-supervised', 'supervised', 'reinforcement',
            'fine-tuning', 'pre-training', 'contrastive', 'adversarial'
        ]
        
        for kw in method_keywords:
            if kw in text_lower:
                methods.append(kw)
        
        if methods:
            return f"Uses {', '.join(methods[:3])}"
        
        # Fallback: use title keywords
        return f"Approach from: {title[:50]}"
    
    def _extract_datasets(self, text: str) -> List[str]:
        """Extract dataset names from text"""
        datasets = []
        
        # Common benchmark datasets
        known_datasets = [
            'ImageNet', 'COCO', 'CIFAR', 'MNIST', 'GLUE', 'SuperGLUE',
            'SQuAD', 'WikiText', 'Penn Treebank', 'WMT', 'C4', 'The Pile',
            'Common Crawl', 'WebText', 'OpenWebText', 'BookCorpus',
            'MMLU', 'HellaSwag', 'ARC', 'TruthfulQA', 'HumanEval'
        ]
        
        for ds in known_datasets:
            if ds.lower() in text.lower():
                datasets.append(ds)
        
        return datasets[:5] if datasets else ["Not specified"]
    
    def _extract_results(self, text: str) -> List[str]:
        """Extract key results from text"""
        results = []
        
        # Look for percentage improvements or scores
        import re
        
        # Pattern: X% improvement or accuracy of X%
        patterns = [
            r'(\d+\.?\d*)%\s*(?:improvement|better|accuracy|F1)',
            r'achieves?\s*(\d+\.?\d*)%',
            r'outperforms?\s+by\s+(\d+\.?\d*)%',
            r'state-of-the-art',
            r'SOTA'
        ]
        
        for pattern in patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                if pattern in ['state-of-the-art', 'SOTA']:
                    results.append("Achieves state-of-the-art results")
                else:
                    for m in matches[:2]:
                        if isinstance(m, str) and m:
                            results.append(f"{m}% performance")
        
        return results[:3] if results else ["Results in paper"]
    
    def _extract_contributions(self, text: str) -> List[str]:
        """Extract key contributions"""
        contributions = []
        
        # Look for contribution keywords
        keywords = ['propose', 'introduce', 'present', 'novel', 'first', 'new method']
        
        sentences = text.split('.')
        for sent in sentences[:50]:  # Check first 50 sentences
            sent_lower = sent.lower()
            for kw in keywords:
                if kw in sent_lower and len(sent) < 200:
                    contributions.append(sent.strip())
                    break
        
        return contributions[:3] if contributions else ["See paper for contributions"]
    
    def _extract_limitations(self, text: str) -> List[str]:
        """Extract limitations"""
        limitations = []
        
        keywords = ['limitation', 'drawback', 'weakness', 'future work', 'does not']
        
        sentences = text.split('.')
        for sent in sentences:
            sent_lower = sent.lower()
            for kw in keywords:
                if kw in sent_lower and len(sent) < 200:
                    limitations.append(sent.strip())
                    break
        
        return limitations[:2] if limitations else ["Not explicitly stated"]
    
    def _generate_table(
        self,
        summaries: List[PaperSummary],
        aspect: ComparisonAspect
    ) -> ComparativeTable:
        """Generate a comparative table for an aspect"""
        headers = [s.title[:30] + "..." if len(s.title) > 30 else s.title for s in summaries]
        paper_ids = [s.paper_id for s in summaries]
        rows = []
        
        if aspect == ComparisonAspect.METHODOLOGY:
            rows.append(ComparisonRow(
                aspect="Approach",
                paper_values={s.paper_id: s.methodology for s in summaries}
            ))
        
        elif aspect == ComparisonAspect.DATASETS:
            rows.append(ComparisonRow(
                aspect="Datasets Used",
                paper_values={s.paper_id: ", ".join(s.datasets[:3]) for s in summaries}
            ))
        
        elif aspect == ComparisonAspect.RESULTS:
            rows.append(ComparisonRow(
                aspect="Key Results",
                paper_values={s.paper_id: "; ".join(s.key_results[:2]) for s in summaries}
            ))
        
        elif aspect == ComparisonAspect.CONTRIBUTIONS:
            rows.append(ComparisonRow(
                aspect="Main Contribution",
                paper_values={s.paper_id: s.contributions[0] if s.contributions else "-" for s in summaries}
            ))
        
        elif aspect == ComparisonAspect.LIMITATIONS:
            rows.append(ComparisonRow(
                aspect="Limitations",
                paper_values={s.paper_id: s.limitations[0] if s.limitations else "-" for s in summaries}
            ))
        
        return ComparativeTable(
            table_type=aspect,
            headers=headers,
            paper_ids=paper_ids,
            rows=rows
        )
    
    def _find_consensus(self, summaries: List[PaperSummary]) -> List[ConsensusItem]:
        """Find consensus findings across papers"""
        consensus = []
        
        # Check for common datasets
        all_datasets: Dict[str, List[str]] = {}
        for s in summaries:
            for ds in s.datasets:
                if ds not in all_datasets:
                    all_datasets[ds] = []
                all_datasets[ds].append(s.paper_id)
        
        for ds, paper_ids in all_datasets.items():
            if len(paper_ids) >= 2 and ds != "Not specified":
                consensus.append(ConsensusItem(
                    finding=f"Papers use {ds} for evaluation",
                    paper_ids=paper_ids,
                    confidence=len(paper_ids) / len(summaries),
                    evidence=[f"Used in {len(paper_ids)} papers"]
                ))
        
        # Check for common methodologies
        method_keywords = ['transformer', 'attention', 'pre-training', 'fine-tuning']
        for kw in method_keywords:
            papers_with_kw = [
                s.paper_id for s in summaries
                if kw in s.methodology.lower()
            ]
            if len(papers_with_kw) >= 2:
                consensus.append(ConsensusItem(
                    finding=f"Papers use {kw} as core technique",
                    paper_ids=papers_with_kw,
                    confidence=len(papers_with_kw) / len(summaries),
                    evidence=[f"Found in {len(papers_with_kw)} papers"]
                ))
        
        return consensus[:5]
    
    def _find_contradictions(self, summaries: List[PaperSummary]) -> List[Contradiction]:
        """Find contradictions between papers"""
        contradictions = []
        
        # This is a simplified implementation
        # A real implementation would use LLM to analyze claims
        
        # Check for papers with different results on same dataset
        dataset_results: Dict[str, List[Tuple[str, str]]] = {}
        
        for s in summaries:
            for ds in s.datasets:
                if ds not in dataset_results:
                    dataset_results[ds] = []
                results_str = "; ".join(s.key_results[:2])
                dataset_results[ds].append((s.paper_id, results_str))
        
        # Look for potential conflicts (different claims about same benchmark)
        for ds, paper_results in dataset_results.items():
            if len(paper_results) >= 2 and ds != "Not specified":
                # Check if results mention different numbers
                p1_id, p1_res = paper_results[0]
                p2_id, p2_res = paper_results[1]
                
                if p1_res != p2_res and "%" in p1_res and "%" in p2_res:
                    contradictions.append(Contradiction(
                        topic=f"Results on {ds}",
                        paper1_id=p1_id,
                        paper1_claim=p1_res,
                        paper2_id=p2_id,
                        paper2_claim=p2_res,
                        severity="minor"  # Different results isn't necessarily contradiction
                    ))
        
        return contradictions[:3]
    
    def _generate_overall_summary(
        self,
        summaries: List[PaperSummary],
        consensus: List[ConsensusItem],
        contradictions: List[Contradiction]
    ) -> str:
        """Generate overall summary of multi-paper analysis"""
        lines = [
            f"## Multi-Paper Analysis Summary",
            f"",
            f"Analyzed **{len(summaries)} papers**:",
            ""
        ]
        
        for s in summaries:
            lines.append(f"- {s.title} ({s.year or 'year unknown'})")
        
        lines.append("")
        lines.append("### Key Findings")
        
        if consensus:
            lines.append(f"- **{len(consensus)} consensus points** found across papers")
            for c in consensus[:3]:
                lines.append(f"  - {c.finding}")
        
        if contradictions:
            lines.append(f"- **{len(contradictions)} potential differences** noted")
        
        lines.append("")
        lines.append("### Methodology Comparison")
        for s in summaries:
            lines.append(f"- **{s.title[:30]}**: {s.methodology}")
        
        return "\n".join(lines)
    
    def generate_comparison_table(
        self,
        papers: List[Paper],
        aspect: ComparisonAspect
    ) -> ComparativeTable:
        """Generate a single comparative table"""
        summaries = [self._summarize_paper(p) for p in papers]
        return self._generate_table(summaries, aspect)
    
    def process(
        self,
        papers: List[Paper],
        aspects: List[str] = None
    ) -> AgentResponse:
        """
        Process multi-paper analysis request.
        
        Args:
            papers: List of papers to compare
            aspects: Aspects to compare (as strings)
            
        Returns:
            AgentResponse with analysis
        """
        logger.info(f"Multi-paper analysis for {len(papers)} papers")
        
        try:
            # Convert string aspects to enum
            aspect_enums = None
            if aspects:
                aspect_enums = [ComparisonAspect(a) for a in aspects if a in [e.value for e in ComparisonAspect]]
            
            analysis = self.analyze_papers(papers, aspect_enums)
            
            return AgentResponse(
                content=analysis.overall_summary,
                metadata=analysis.to_dict(),
                sources=[f"Paper: {s.title}" for s in analysis.paper_summaries],
                confidence=0.8
            )
            
        except Exception as e:
            logger.error(f"Multi-paper analysis failed: {e}")
            return AgentResponse(
                content=f"Analysis failed: {str(e)}",
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )

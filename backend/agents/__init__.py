"""
Research Paper Explainer - Agents Module

Specialized AI agents for paper analysis.
"""

from .base import BaseAgent
from .explainer import ExplainerAgent, ComplexityLevel
from .qa_agent import QAAgent
from .visual_analyzer import VisualAnalyzerAgent, FigureAnalysis, VisualSummary, FigureType
from .citation_analyzer import CitationAnalyzerAgent, Reference, CitationContext, CitationSummary, CitationType
from .report_generator import ReportGeneratorAgent, PaperReport, ReportSection
from .diagram_generator import DiagramGeneratorAgent, DiagramType, GeneratedDiagram, DiagramSet
from .equation_explainer import EquationExplainerAgent, EquationExplanation, Variable
from .knowledge_graph import KnowledgeGraphAgent, CitationGraph, GraphNode, GraphEdge, ResearchLineage, RelationshipType
from .semantic_discovery import SemanticDiscoveryAgent, SimilarPaper, AuthorProfile, ResearchTrend, TrendAnalysis, SimilarityType
from .interactive_paper import InteractivePaperAgent, GlossaryTerm, Glossary, PaperSection, Annotation
from .multi_paper_analyzer import MultiPaperAnalyzerAgent, PaperSummary, ComparativeTable, ConsensusItem, Contradiction, ComparisonAspect
from .reproduction_assistant import ReproductionAssistantAgent, CodeSnippet, DatasetInfo, Hyperparameter, TrainingConfig, ReproductionGuide
from .reading_prioritization import ReadingPrioritizationAgent, RelevanceScore, ReadingEstimate, PaperPriority, SectionAnalysis, ReadingGuide, DifficultyLevel, SectionImportance
from .export_integration import ExportIntegrationAgent, BibTeXEntry, RISEntry, SlideDeck, Slide, AudioScript
from .collaboration import CollaborationAgent, PaperClub, DiscussionThread, ExpertAnnotation, ClubMember, UserRole
from .teaching_agent import TeachingAgent, ScaffoldLevel, ExplanationMode, QuestionLevel, Analogy, ConceptChunk, ComprehensionQuestion, Prerequisite, LearningPath, LearningPathStep, ScaffoldedExplanation, ELI5Explanation, FeynmanValidation
from .writing_assistant import WritingAssistantAgent, CitationType, ReviewStyle, CitationSuggestion, LiteratureSection, LiteratureReview, AbstractDraft, MethodologyTemplate, ChartSpec, ResultsVisualization
from .user_profile import UserProfileAgent, MasteryLevel, ConceptKnowledge, ReadingSession, QuizResult, UserKnowledgeProfile, SpacedRepetitionItem, AdaptedExplanation, PaperRecommendation
from .advanced_search import AdvancedSearchAgent, SearchFacet, ParsedQuery, FacetedSearchResult, SavedSearch
from .domain_specializer import DomainSpecializerAgent, DomainType, DomainTerm, DomainVocabulary, DomainExplanation, TrainingExample
from .orchestrator import Orchestrator

# Deep Research Agents
from .research_planner import ResearchPlannerAgent, ResearchPlan, ResearchScope
from .web_crawler import WebCrawlerAgent, SearchResult, SourceType
from .synthesis import SynthesisAgent, LiteratureReview as SynthesisLitReview, PaperAnalysis
from .deep_research_orchestrator import DeepResearchOrchestrator, ResearchTask, ResearchStatus

__all__ = [
    "BaseAgent",
    "ExplainerAgent", "ComplexityLevel",
    "QAAgent",
    "VisualAnalyzerAgent", "FigureAnalysis", "VisualSummary", "FigureType",
    "CitationAnalyzerAgent", "Reference", "CitationContext", "CitationSummary", "CitationType",
    "ReportGeneratorAgent", "PaperReport", "ReportSection",
    "DiagramGeneratorAgent", "DiagramType", "GeneratedDiagram", "DiagramSet",
    "EquationExplainerAgent", "EquationExplanation", "Variable",
    "KnowledgeGraphAgent", "CitationGraph", "GraphNode", "GraphEdge", "ResearchLineage", "RelationshipType",
    "SemanticDiscoveryAgent", "SimilarPaper", "AuthorProfile", "ResearchTrend", "TrendAnalysis", "SimilarityType",
    "InteractivePaperAgent", "GlossaryTerm", "Glossary", "PaperSection", "Annotation",
    "MultiPaperAnalyzerAgent", "PaperSummary", "ComparativeTable", "ConsensusItem", "Contradiction", "ComparisonAspect",
    "ReproductionAssistantAgent", "CodeSnippet", "DatasetInfo", "Hyperparameter", "TrainingConfig", "ReproductionGuide",
    "ReadingPrioritizationAgent", "RelevanceScore", "ReadingEstimate", "PaperPriority", "SectionAnalysis", "ReadingGuide", "DifficultyLevel", "SectionImportance",
    "ExportIntegrationAgent", "BibTeXEntry", "RISEntry", "SlideDeck", "Slide", "AudioScript",
    "CollaborationAgent", "PaperClub", "DiscussionThread", "ExpertAnnotation", "ClubMember", "UserRole",
    "TeachingAgent", "ScaffoldLevel", "ExplanationMode", "QuestionLevel", "Analogy", "ConceptChunk", "ComprehensionQuestion", "Prerequisite", "LearningPath", "LearningPathStep", "ScaffoldedExplanation", "ELI5Explanation", "FeynmanValidation",
    "WritingAssistantAgent", "CitationType", "ReviewStyle", "CitationSuggestion", "LiteratureSection", "LiteratureReview", "AbstractDraft", "MethodologyTemplate", "ChartSpec", "ResultsVisualization",
    "Orchestrator",
    # Deep Research
    "ResearchPlannerAgent", "ResearchPlan", "ResearchScope",
    "WebCrawlerAgent", "SearchResult", "SourceType",
    "SynthesisAgent", "SynthesisLitReview", "PaperAnalysis",
    "DeepResearchOrchestrator", "ResearchTask", "ResearchStatus",
    # Domain Specialization (Feature #10)
    "DomainSpecializerAgent", "DomainType", "DomainTerm", "DomainVocabulary", "DomainExplanation", "TrainingExample",
]



"""
🎯 Intent Analyzer
==================

Natural language to structured mission intent parsing.

This module handles:
- Parsing natural language requests into MissionIntent objects
- Extracting objectives, constraints, and success criteria
- Entity recognition and keyword extraction
- Query expansion and seed URL generation

Uses LLM-based parsing when available, with fallback to rule-based.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from .core_types import (
    MissionIntent,
    IntentType,
    Objective,
    Constraint,
    ConstraintType,
    SuccessCriteria,
    MissionPriority,
)

logger = logging.getLogger(__name__)


# =============================================================================
# INTENT CLASSIFICATION
# =============================================================================

class IntentClassifier:
    """
    Classifies natural language into intent types.
    
    Uses keyword matching and pattern recognition.
    """
    
    def __init__(self):
        # Intent type patterns
        self.patterns: Dict[IntentType, List[str]] = {
            IntentType.RESEARCH: [
                r"\bfind\s+(?:papers?|research|articles?|studies|publications?)\b",
                r"\bresearch\s+(?:on|about|into)\b",
                r"\blook\s+(?:up|for)\s+(?:papers?|research)\b",
                r"\bsearch\s+(?:for\s+)?(?:papers?|research|literature)\b",
                r"\bwhat\s+(?:is|are)\s+the\s+latest\b",
                r"\bstate\s+of\s+the\s+art\b",
                r"\bsota\b",
            ],
            IntentType.ACQUISITION: [
                r"\bdownload\b",
                r"\bget\s+(?:the\s+)?(?:pdf|paper|code|dataset)\b",
                r"\bfetch\b",
                r"\bacquire\b",
                r"\bretrieve\b",
                r"\bcollect\b",
            ],
            IntentType.ANALYSIS: [
                r"\banalyze\b",
                r"\bcompare\b",
                r"\bevaluate\b",
                r"\bassess\b",
                r"\bsummarize\b",
                r"\bexplain\b",
                r"\bwhat\s+are\s+the\s+differences\b",
            ],
            IntentType.MONITORING: [
                r"\bmonitor\b",
                r"\bwatch\s+(?:for|out)\b",
                r"\btrack\b",
                r"\bnotify\s+(?:me\s+)?when\b",
                r"\balert\b",
                r"\bkeep\s+(?:me\s+)?updated\b",
            ],
            IntentType.SYNTHESIS: [
                r"\bcreate\s+(?:a\s+)?summary\b",
                r"\bcompile\b",
                r"\bgenerate\s+(?:a\s+)?report\b",
                r"\bcombine\b",
                r"\bsynthesize\b",
                r"\bbuild\s+(?:a\s+)?(?:overview|summary)\b",
            ],
            IntentType.VERIFICATION: [
                r"\bverify\b",
                r"\bconfirm\b",
                r"\bcheck\s+if\b",
                r"\bvalidate\b",
                r"\bis\s+it\s+true\b",
                r"\bfact\s*check\b",
            ],
            IntentType.EXPLORATION: [
                r"\bexplore\b",
                r"\bdiscover\b",
                r"\bwhat\s+else\b",
                r"\brelated\s+to\b",
                r"\bsimilar\s+to\b",
                r"\bwhat\s+about\b",
            ],
        }
        
        # Compile patterns
        self.compiled = {
            intent: [re.compile(p, re.IGNORECASE) for p in patterns]
            for intent, patterns in self.patterns.items()
        }
    
    def classify(self, text: str) -> Tuple[IntentType, float]:
        """
        Classify text into an intent type.
        
        Args:
            text: Natural language input
            
        Returns:
            Tuple of (IntentType, confidence)
        """
        text_lower = text.lower()
        scores = {}
        
        for intent, patterns in self.compiled.items():
            matches = sum(1 for p in patterns if p.search(text_lower))
            scores[intent] = matches / len(patterns) if patterns else 0
        
        if not scores or max(scores.values()) == 0:
            return IntentType.RESEARCH, 0.3  # Default to research
        
        best_intent = max(scores, key=scores.get)
        confidence = min(scores[best_intent] * 2, 1.0)  # Scale up scores
        
        return best_intent, confidence


# =============================================================================
# OBJECTIVE EXTRACTION
# =============================================================================

class ObjectiveExtractor:
    """
    Extracts structured objectives from natural language.
    """
    
    def __init__(self):
        # Action verb patterns
        self.action_patterns = {
            "FIND": [r"\bfind\b", r"\bsearch\b", r"\bdiscover\b", r"\blocate\b"],
            "FILTER": [r"\bfilter\b", r"\bonly\b", r"\bwith\b", r"\bthat\s+have\b"],
            "PRIORITIZE": [r"\bprioritize\b", r"\bfocus\s+on\b", r"\bespecially\b", r"\bmainly\b"],
            "DOWNLOAD": [r"\bdownload\b", r"\bget\b", r"\bfetch\b", r"\bretrieve\b"],
            "ANALYZE": [r"\banalyze\b", r"\bcompare\b", r"\bevaluate\b"],
            "EXTRACT": [r"\bextract\b", r"\bpull\s+out\b", r"\bget\s+(?:the\s+)?data\b"],
            "SUMMARIZE": [r"\bsummarize\b", r"\bcondense\b", r"\bbrief\b"],
        }
        
        # Target patterns
        self.target_patterns = {
            "papers": r"\bpapers?\b",
            "articles": r"\barticles?\b",
            "research": r"\bresearch\b",
            "code": r"\bcode\b|\bimplementations?\b|\brepos?\b",
            "datasets": r"\bdatasets?\b|\bdata\b",
            "benchmarks": r"\bbenchmarks?\b|\bresults?\b|\bscores?\b",
            "authors": r"\bauthors?\b|\bresearchers?\b",
            "citations": r"\bcitations?\b|\breferences?\b",
        }
        
        # Compile patterns
        self.compiled_actions = {
            action: [re.compile(p, re.IGNORECASE) for p in patterns]
            for action, patterns in self.action_patterns.items()
        }
        self.compiled_targets = {
            target: re.compile(pattern, re.IGNORECASE)
            for target, pattern in self.target_patterns.items()
        }
    
    def extract(self, text: str) -> List[Objective]:
        """
        Extract objectives from natural language.
        
        Args:
            text: Natural language input
            
        Returns:
            List of Objective objects
        """
        objectives = []
        priority = 1
        
        # Split into clauses
        clauses = re.split(r'[,;]|\band\b|\bthen\b', text)
        
        for clause in clauses:
            clause = clause.strip()
            if not clause:
                continue
            
            # Find action type
            action_type = self._find_action(clause)
            
            # Find target
            target = self._find_target(clause)
            
            # Extract qualifiers
            qualifiers = self._extract_qualifiers(clause)
            
            if action_type or target:
                obj = Objective(
                    type=action_type or "FIND",
                    target=target or "information",
                    qualifiers=qualifiers,
                    priority=priority,
                )
                objectives.append(obj)
                priority += 1
        
        # If no objectives found, create a default
        if not objectives:
            objectives.append(Objective(
                type="FIND",
                target="information",
                qualifiers=self._extract_qualifiers(text),
                priority=1,
            ))
        
        return objectives
    
    def _find_action(self, text: str) -> Optional[str]:
        """Find the action type in text."""
        for action, patterns in self.compiled_actions.items():
            for pattern in patterns:
                if pattern.search(text):
                    return action
        return None
    
    def _find_target(self, text: str) -> Optional[str]:
        """Find the target in text."""
        for target, pattern in self.compiled_targets.items():
            if pattern.search(text):
                return target
        return None
    
    def _extract_qualifiers(self, text: str) -> List[str]:
        """Extract qualifying adjectives and phrases."""
        qualifiers = []
        
        # Time-related
        time_words = re.findall(
            r'\b(recent|latest|new|last\s+\d+\s+\w+|from\s+\d{4}|since\s+\d{4})\b',
            text, re.IGNORECASE
        )
        qualifiers.extend(time_words)
        
        # Quality-related
        quality_words = re.findall(
            r'\b(best|top|influential|cited|popular|important|key)\b',
            text, re.IGNORECASE
        )
        qualifiers.extend(quality_words)
        
        # Domain-specific terms (noun phrases after prepositions)
        domain_phrases = re.findall(
            r'(?:on|about|regarding|for|with)\s+([\w\s-]+?)(?:\s+(?:and|or|that|with|,|$))',
            text, re.IGNORECASE
        )
        qualifiers.extend([p.strip() for p in domain_phrases])
        
        return list(set(qualifiers))


# =============================================================================
# CONSTRAINT PARSER
# =============================================================================

class ConstraintParser:
    """
    Parses constraints from natural language.
    """
    
    def __init__(self):
        # Temporal patterns
        self.temporal_patterns = [
            (r'\blast\s+(\d+)\s+(days?|weeks?|months?|years?)\b', self._parse_relative_time),
            (r'\bsince\s+(\d{4})\b', self._parse_since_year),
            (r'\bfrom\s+(\d{4})\b', self._parse_since_year),
            (r'\brecent\b', lambda m: ("recent", "7 days")),
            (r'\blatest\b', lambda m: ("latest", "30 days")),
            (r'\b(2\d{3})\b', self._parse_year_mention),
        ]
        
        # Quantity patterns
        self.quantity_patterns = [
            (r'\bat\s+least\s+(\d+)\b', lambda m: ("gte", int(m.group(1)))),
            (r'\bmore\s+than\s+(\d+)\b', lambda m: ("gt", int(m.group(1)))),
            (r'\bless\s+than\s+(\d+)\b', lambda m: ("lt", int(m.group(1)))),
            (r'\bup\s+to\s+(\d+)\b', lambda m: ("lte", int(m.group(1)))),
            (r'\btop\s+(\d+)\b', lambda m: ("top", int(m.group(1)))),
        ]
        
        # Quality patterns
        self.quality_patterns = [
            (r'\bhigh(?:ly)?\s+cited\b', lambda m: ("citation_count", "high")),
            (r'\binfluential\b', lambda m: ("influence", "high")),
            (r'\bwith\s+code\b', lambda m: ("has_code", True)),
            (r'\bopen\s+source\b', lambda m: ("has_code", True)),
            (r'\bpeer[- ]?reviewed\b', lambda m: ("peer_reviewed", True)),
        ]
        
        # Source patterns
        self.source_patterns = [
            (r'\bfrom\s+(arxiv|huggingface|semantic\s*scholar|github)\b', 
             lambda m: ("source", m.group(1).lower().replace(" ", "_"))),
            (r'\bon\s+(arxiv|huggingface)\b',
             lambda m: ("source", m.group(1).lower())),
        ]
    
    def parse(self, text: str) -> List[Constraint]:
        """
        Parse constraints from natural language.
        
        Args:
            text: Natural language input
            
        Returns:
            List of Constraint objects
        """
        constraints = []
        text_lower = text.lower()
        
        # Parse temporal constraints
        for pattern, parser in self.temporal_patterns:
            match = re.search(pattern, text_lower)
            if match:
                name, value = parser(match)
                constraints.append(Constraint(
                    type=ConstraintType.TEMPORAL,
                    name=name,
                    value=value,
                ))
                break  # Only one temporal constraint
        
        # Parse quantity constraints
        for pattern, parser in self.quantity_patterns:
            match = re.search(pattern, text_lower)
            if match:
                op, value = parser(match)
                constraints.append(Constraint(
                    type=ConstraintType.QUANTITY,
                    name="count",
                    value=value,
                    operator=op,
                ))
        
        # Parse quality constraints
        for pattern, parser in self.quality_patterns:
            match = re.search(pattern, text_lower)
            if match:
                name, value = parser(match)
                constraints.append(Constraint(
                    type=ConstraintType.QUALITY,
                    name=name,
                    value=value,
                ))
        
        # Parse source constraints
        for pattern, parser in self.source_patterns:
            match = re.search(pattern, text_lower)
            if match:
                name, value = parser(match)
                constraints.append(Constraint(
                    type=ConstraintType.SOURCE,
                    name=name,
                    value=value,
                ))
        
        return constraints
    
    def _parse_relative_time(self, match: re.Match) -> Tuple[str, str]:
        """Parse relative time expressions."""
        amount = int(match.group(1))
        unit = match.group(2).rstrip('s')  # Normalize to singular
        return ("relative", f"{amount} {unit}s")
    
    def _parse_since_year(self, match: re.Match) -> Tuple[str, str]:
        """Parse 'since YEAR' expressions."""
        year = int(match.group(1))
        return ("since", str(year))
    
    def _parse_year_mention(self, match: re.Match) -> Tuple[str, str]:
        """Parse year mentions in context."""
        year = int(match.group(1))
        current_year = datetime.utcnow().year
        if year >= current_year - 5:  # Only recent years
            return ("year", str(year))
        return ("year", str(current_year))


# =============================================================================
# ENTITY & KEYWORD EXTRACTION
# =============================================================================

class EntityExtractor:
    """
    Extracts entities and keywords from natural language.
    """
    
    def __init__(self):
        # Domain-specific entities
        self.domain_patterns = {
            "ai_ml": [
                r'\b(transformer|attention|llm|gpt|bert|vision|language\s+model)\b',
                r'\b(neural\s+network|deep\s+learning|machine\s+learning)\b',
                r'\b(reinforcement\s+learning|rl|ppo|dpo)\b',
                r'\b(diffusion|generation|synthesis)\b',
            ],
            "robotics": [
                r'\b(robot|manipulation|grasping|navigation)\b',
                r'\b(autonomous|self[- ]driving|vehicle)\b',
            ],
            "nlp": [
                r'\b(nlu|nlp|sentiment|translation|summarization)\b',
                r'\b(qa|question\s+answering|rag|retrieval)\b',
            ],
            "cv": [
                r'\b(computer\s+vision|image|video|detection|segmentation)\b',
                r'\b(recognition|classification|object\s+detection)\b',
            ],
        }
        
        # Stop words to filter
        self.stop_words = {
            "the", "a", "an", "and", "or", "but", "in", "on", "at", "to",
            "for", "of", "with", "by", "from", "as", "is", "was", "are",
            "been", "be", "have", "has", "had", "do", "does", "did",
            "will", "would", "could", "should", "may", "might", "must",
            "that", "which", "who", "whom", "this", "these", "those",
            "i", "you", "he", "she", "it", "we", "they", "what", "where",
            "when", "why", "how", "all", "each", "every", "both", "few",
            "more", "most", "other", "some", "such", "no", "not", "only",
            "same", "so", "than", "too", "very", "just", "about", "also",
        }
        
        self.compiled_domains = {
            domain: [re.compile(p, re.IGNORECASE) for p in patterns]
            for domain, patterns in self.domain_patterns.items()
        }
    
    def extract_entities(self, text: str) -> List[str]:
        """Extract domain entities from text."""
        entities = []
        
        for domain, patterns in self.compiled_domains.items():
            for pattern in patterns:
                matches = pattern.findall(text)
                entities.extend(matches)
        
        # Deduplicate and normalize
        entities = list(set(e.lower().strip() for e in entities))
        return entities
    
    def extract_keywords(self, text: str, max_keywords: int = 10) -> List[str]:
        """Extract important keywords from text."""
        # Simple tokenization
        words = re.findall(r'\b\w+\b', text.lower())
        
        # Filter stop words and short words
        keywords = [
            w for w in words 
            if w not in self.stop_words and len(w) > 2
        ]
        
        # Count frequencies
        freq = {}
        for w in keywords:
            freq[w] = freq.get(w, 0) + 1
        
        # Sort by frequency
        sorted_keywords = sorted(freq.keys(), key=lambda k: -freq[k])
        
        return sorted_keywords[:max_keywords]
    
    def expand_query(self, keywords: List[str]) -> List[str]:
        """Expand keywords with related terms."""
        expanded = list(keywords)
        
        # Simple synonym expansion
        synonyms = {
            "ml": ["machine learning"],
            "ai": ["artificial intelligence"],
            "llm": ["large language model"],
            "nlp": ["natural language processing"],
            "cv": ["computer vision"],
            "rl": ["reinforcement learning"],
            "sota": ["state of the art", "state-of-the-art"],
        }
        
        for kw in keywords:
            kw_lower = kw.lower()
            if kw_lower in synonyms:
                expanded.extend(synonyms[kw_lower])
        
        return list(set(expanded))


# =============================================================================
# SEED URL GENERATOR
# =============================================================================

class SeedURLGenerator:
    """
    Generates seed URLs based on intent and entities.
    """
    
    def __init__(self):
        self.source_templates = {
            IntentType.RESEARCH: [
                "https://arxiv.org/search/?query={query}&searchtype=all",
                "https://scholar.google.com/scholar?q={query}",
                "https://www.semanticscholar.org/search?q={query}",
                "https://paperswithcode.com/search?q={query}",
            ],
            IntentType.ACQUISITION: [
                "https://arxiv.org/search/?query={query}&searchtype=all",
                "https://huggingface.co/papers?search={query}",
                "https://github.com/search?q={query}&type=repositories",
            ],
            IntentType.MONITORING: [
                "https://arxiv.org/list/cs.AI/recent",
                "https://arxiv.org/list/cs.LG/recent",
                "https://huggingface.co/papers",
            ],
        }
        
        self.category_urls = {
            "ai_ml": [
                "https://arxiv.org/list/cs.AI/recent",
                "https://arxiv.org/list/cs.LG/recent",
            ],
            "nlp": [
                "https://arxiv.org/list/cs.CL/recent",
            ],
            "cv": [
                "https://arxiv.org/list/cs.CV/recent",
            ],
            "robotics": [
                "https://arxiv.org/list/cs.RO/recent",
            ],
        }
    
    def generate(
        self, 
        intent_type: IntentType,
        keywords: List[str],
        entities: List[str],
    ) -> List[str]:
        """
        Generate seed URLs for exploration.
        
        Args:
            intent_type: The classified intent type
            keywords: Extracted keywords
            entities: Extracted entities
            
        Returns:
            List of seed URLs
        """
        seeds = []
        
        # Get templates for intent type
        templates = self.source_templates.get(intent_type, [])
        
        # Build query string
        query_parts = keywords[:5] + entities[:3]
        query = "+".join(query_parts[:6])
        
        # Generate URLs from templates
        for template in templates:
            try:
                url = template.format(query=query)
                seeds.append(url)
            except Exception:
                pass
        
        # Add category-specific URLs
        for entity in entities:
            entity_lower = entity.lower()
            for category, urls in self.category_urls.items():
                if category in entity_lower or entity_lower in category:
                    seeds.extend(urls)
        
        return list(set(seeds))


# =============================================================================
# INTENT ANALYZER (INTEGRATED)
# =============================================================================

class IntentAnalyzer:
    """
    Complete intent analysis system.
    
    Transforms natural language requests into structured MissionIntent objects.
    """
    
    def __init__(self, llm_parser: Optional[Callable] = None):
        self.classifier = IntentClassifier()
        self.objective_extractor = ObjectiveExtractor()
        self.constraint_parser = ConstraintParser()
        self.entity_extractor = EntityExtractor()
        self.seed_generator = SeedURLGenerator()
        
        # Optional LLM-based parser for enhanced accuracy
        self.llm_parser = llm_parser
    
    def analyze(self, raw_input: str) -> MissionIntent:
        """
        Analyze natural language input into a structured MissionIntent.
        
        Args:
            raw_input: Natural language request from user
            
        Returns:
            Structured MissionIntent object
        """
        logger.info(f"Analyzing intent: {raw_input[:100]}...")
        
        # If LLM parser available, use it
        if self.llm_parser:
            try:
                return self._llm_analyze(raw_input)
            except Exception as e:
                logger.warning(f"LLM parsing failed, falling back to rules: {e}")
        
        # Rule-based parsing
        return self._rule_based_analyze(raw_input)
    
    def _rule_based_analyze(self, raw_input: str) -> MissionIntent:
        """Rule-based intent analysis."""
        # Classify intent type
        intent_type, type_confidence = self.classifier.classify(raw_input)
        
        # Extract objectives
        objectives = self.objective_extractor.extract(raw_input)
        
        # Parse constraints
        constraints = self.constraint_parser.parse(raw_input)
        
        # Extract entities and keywords
        entities = self.entity_extractor.extract_entities(raw_input)
        keywords = self.entity_extractor.extract_keywords(raw_input)
        expanded_keywords = self.entity_extractor.expand_query(keywords)
        
        # Generate seed URLs
        seed_urls = self.seed_generator.generate(intent_type, keywords, entities)
        
        # Build primary goal from objectives
        if objectives:
            primary_goal = f"{objectives[0].type}: {objectives[0].target}"
            if objectives[0].qualifiers:
                primary_goal += f" ({', '.join(objectives[0].qualifiers[:3])})"
        else:
            primary_goal = "Find relevant information"
        
        # Build success criteria
        quantity_constraint = next(
            (c for c in constraints if c.type == ConstraintType.QUANTITY),
            None
        )
        min_results = quantity_constraint.value if quantity_constraint else 10
        
        success_criteria = SuccessCriteria(
            min_results=min_results,
            min_relevance=0.6,
            required_fields=self._infer_required_fields(objectives),
        )
        
        # Determine priority
        priority = self._infer_priority(raw_input)
        
        # Calculate overall confidence
        confidence = type_confidence * 0.6 + (len(keywords) / 10) * 0.4
        
        return MissionIntent(
            raw_input=raw_input,
            intent_type=intent_type,
            primary_goal=primary_goal,
            objectives=objectives,
            constraints=constraints,
            success_criteria=success_criteria,
            entities=entities,
            keywords=expanded_keywords,
            seed_urls=seed_urls[:10],
            priority=priority,
            confidence=min(confidence, 1.0),
        )
    
    def _llm_analyze(self, raw_input: str) -> MissionIntent:
        """LLM-based intent analysis (placeholder for future integration)."""
        # This would call the LLM to parse the intent
        # For now, fall back to rule-based
        return self._rule_based_analyze(raw_input)
    
    def _infer_required_fields(self, objectives: List[Objective]) -> List[str]:
        """Infer required result fields from objectives."""
        fields = ["title", "url"]
        
        for obj in objectives:
            target = obj.target.lower()
            
            if "code" in target:
                fields.append("code_url")
            if "paper" in target or "research" in target:
                fields.extend(["abstract", "authors"])
            if "benchmark" in target or "result" in target:
                fields.append("benchmark_scores")
            if "citation" in target:
                fields.append("citation_count")
        
        return list(set(fields))
    
    def _infer_priority(self, text: str) -> MissionPriority:
        """Infer mission priority from text."""
        text_lower = text.lower()
        
        if any(w in text_lower for w in ["urgent", "asap", "immediately", "critical"]):
            return MissionPriority.CRITICAL
        if any(w in text_lower for w in ["important", "priority", "need"]):
            return MissionPriority.HIGH
        if any(w in text_lower for w in ["when you can", "eventually", "low priority"]):
            return MissionPriority.BACKGROUND
        
        return MissionPriority.NORMAL

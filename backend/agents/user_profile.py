"""
User Profile Agent - Phase 19

Personalized learning with:
- User knowledge profiles
- Adaptive explanations based on understanding
- Spaced repetition for concept review
- Reading history analytics
- Paper recommendations
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Set
from datetime import datetime, timedelta
from enum import Enum
import json
import math
from pathlib import Path


class MasteryLevel(Enum):
    """Levels of concept mastery."""
    UNKNOWN = "unknown"
    NOVICE = "novice"
    FAMILIAR = "familiar"
    PROFICIENT = "proficient"
    EXPERT = "expert"


@dataclass
class ConceptKnowledge:
    """Track knowledge of a single concept."""
    concept: str
    confidence: float  # 0-1
    exposure_count: int
    first_seen: datetime
    last_reviewed: datetime
    correct_answers: int
    total_answers: int
    next_review: datetime
    ease_factor: float = 2.5  # SM-2 algorithm factor
    interval_days: int = 1
    
    def to_dict(self) -> Dict:
        return {
            "concept": self.concept,
            "confidence": self.confidence,
            "exposure_count": self.exposure_count,
            "first_seen": self.first_seen.isoformat(),
            "last_reviewed": self.last_reviewed.isoformat(),
            "correct_answers": self.correct_answers,
            "total_answers": self.total_answers,
            "next_review": self.next_review.isoformat(),
            "mastery": self.mastery_level.value
        }
    
    @property
    def mastery_level(self) -> MasteryLevel:
        """Calculate mastery level from confidence."""
        if self.confidence >= 0.9:
            return MasteryLevel.EXPERT
        elif self.confidence >= 0.7:
            return MasteryLevel.PROFICIENT
        elif self.confidence >= 0.5:
            return MasteryLevel.FAMILIAR
        elif self.confidence > 0:
            return MasteryLevel.NOVICE
        return MasteryLevel.UNKNOWN


@dataclass
class ReadingSession:
    """Record of a paper reading session."""
    paper_id: str
    paper_title: str
    started_at: datetime
    ended_at: Optional[datetime]
    sections_read: List[str]
    time_per_section: Dict[str, int]  # Section -> seconds
    concepts_encountered: List[str]
    questions_answered: int
    
    def to_dict(self) -> Dict:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "sections_read": self.sections_read,
            "time_per_section": self.time_per_section,
            "concepts_encountered": self.concepts_encountered,
            "duration_minutes": self.duration_minutes
        }
    
    @property
    def duration_minutes(self) -> int:
        """Calculate session duration in minutes."""
        if self.ended_at:
            return int((self.ended_at - self.started_at).total_seconds() / 60)
        return 0


@dataclass
class QuizResult:
    """Result of a comprehension quiz."""
    paper_id: str
    concept: str
    question: str
    user_answer: str
    correct: bool
    timestamp: datetime
    difficulty: int  # 1-5
    
    def to_dict(self) -> Dict:
        return {
            "paper_id": self.paper_id,
            "concept": self.concept,
            "question": self.question,
            "user_answer": self.user_answer,
            "correct": self.correct,
            "timestamp": self.timestamp.isoformat(),
            "difficulty": self.difficulty
        }


@dataclass
class UserKnowledgeProfile:
    """Complete user knowledge profile."""
    user_id: str
    user_name: str
    created_at: datetime
    concepts: Dict[str, ConceptKnowledge]
    reading_history: List[ReadingSession]
    quiz_results: List[QuizResult]
    interests: List[str]
    expertise_areas: List[str]
    preferred_complexity: str  # eli5, student, expert
    total_papers_read: int = 0
    total_time_reading: int = 0  # minutes
    
    def to_dict(self) -> Dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "created_at": self.created_at.isoformat(),
            "concepts": {k: v.to_dict() for k, v in self.concepts.items()},
            "reading_history": [r.to_dict() for r in self.reading_history[-10:]],
            "quiz_results": [q.to_dict() for q in self.quiz_results[-20:]],
            "interests": self.interests,
            "expertise_areas": self.expertise_areas,
            "preferred_complexity": self.preferred_complexity,
            "total_papers_read": self.total_papers_read,
            "total_time_reading": self.total_time_reading,
            "overall_mastery": self.overall_mastery
        }
    
    @property
    def overall_mastery(self) -> float:
        """Calculate overall mastery score."""
        if not self.concepts:
            return 0.0
        return sum(c.confidence for c in self.concepts.values()) / len(self.concepts)


@dataclass
class SpacedRepetitionItem:
    """Item due for spaced repetition review."""
    concept: str
    due_date: datetime
    priority: float  # Higher = more urgent
    source_papers: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "concept": self.concept,
            "due_date": self.due_date.isoformat(),
            "priority": self.priority,
            "source_papers": self.source_papers
        }


@dataclass
class AdaptedExplanation:
    """Explanation adapted to user's knowledge level."""
    original_complexity: str
    adapted_complexity: str
    content: str
    prerequisites_assumed: List[str]
    concepts_explained: List[str]
    suggested_followup: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "original_complexity": self.original_complexity,
            "adapted_complexity": self.adapted_complexity,
            "content": self.content,
            "prerequisites_assumed": self.prerequisites_assumed,
            "concepts_explained": self.concepts_explained,
            "suggested_followup": self.suggested_followup
        }


@dataclass
class PaperRecommendation:
    """A recommended paper based on user profile."""
    paper_id: str
    paper_title: str
    reason: str
    relevance_score: float
    difficulty_match: float
    concepts_to_learn: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "reason": self.reason,
            "relevance_score": self.relevance_score,
            "difficulty_match": self.difficulty_match,
            "concepts_to_learn": self.concepts_to_learn
        }


class UserProfileAgent:
    """
    Manages personalized learning profiles and adaptive explanations.
    
    Features:
    1. Track concept understanding over time
    2. Adapt explanations based on knowledge level
    3. Schedule spaced repetition reviews
    4. Analyze reading patterns
    5. Recommend relevant papers
    """
    
    def __init__(self, storage_path: str = "data/user_profiles"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.profiles: Dict[str, UserKnowledgeProfile] = {}
        
        # Concept categories for organizing knowledge
        self.concept_categories = {
            "ml_fundamentals": [
                "supervised learning", "unsupervised learning", "neural network",
                "gradient descent", "loss function", "backpropagation"
            ],
            "deep_learning": [
                "cnn", "rnn", "lstm", "transformer", "attention",
                "embedding", "encoder", "decoder"
            ],
            "nlp": [
                "tokenization", "word embedding", "language model",
                "sequence to sequence", "bert", "gpt"
            ],
            "cv": [
                "convolution", "pooling", "image classification",
                "object detection", "segmentation"
            ]
        }
    
    def get_or_create_profile(self, user_id: str, user_name: str = "") -> UserKnowledgeProfile:
        """Get existing profile or create new one."""
        if user_id in self.profiles:
            return self.profiles[user_id]
        
        # Try to load from storage
        profile_path = self.storage_path / f"{user_id}.json"
        if profile_path.exists():
            profile = self._load_profile(profile_path)
            self.profiles[user_id] = profile
            return profile
        
        # Create new profile
        profile = UserKnowledgeProfile(
            user_id=user_id,
            user_name=user_name or f"User {user_id}",
            created_at=datetime.now(),
            concepts={},
            reading_history=[],
            quiz_results=[],
            interests=[],
            expertise_areas=[],
            preferred_complexity="student"
        )
        self.profiles[user_id] = profile
        return profile
    
    def _load_profile(self, path: Path) -> UserKnowledgeProfile:
        """Load profile from JSON file."""
        with open(path, 'r') as f:
            data = json.load(f)
        
        # Reconstruct objects
        concepts = {}
        for k, v in data.get("concepts", {}).items():
            concepts[k] = ConceptKnowledge(
                concept=v["concept"],
                confidence=v["confidence"],
                exposure_count=v["exposure_count"],
                first_seen=datetime.fromisoformat(v["first_seen"]),
                last_reviewed=datetime.fromisoformat(v["last_reviewed"]),
                correct_answers=v["correct_answers"],
                total_answers=v["total_answers"],
                next_review=datetime.fromisoformat(v["next_review"])
            )
        
        return UserKnowledgeProfile(
            user_id=data["user_id"],
            user_name=data["user_name"],
            created_at=datetime.fromisoformat(data["created_at"]),
            concepts=concepts,
            reading_history=[],  # Simplified - full reconstruction would be more complex
            quiz_results=[],
            interests=data.get("interests", []),
            expertise_areas=data.get("expertise_areas", []),
            preferred_complexity=data.get("preferred_complexity", "student"),
            total_papers_read=data.get("total_papers_read", 0),
            total_time_reading=data.get("total_time_reading", 0)
        )
    
    def save_profile(self, user_id: str):
        """Save profile to storage."""
        if user_id not in self.profiles:
            return
        
        profile = self.profiles[user_id]
        profile_path = self.storage_path / f"{user_id}.json"
        
        with open(profile_path, 'w') as f:
            json.dump(profile.to_dict(), f, indent=2)
    
    def track_concept(
        self,
        user_id: str,
        concept: str,
        understood: bool = True,
        context: str = ""
    ):
        """Track user's understanding of a concept."""
        profile = self.get_or_create_profile(user_id)
        now = datetime.now()
        
        if concept not in profile.concepts:
            profile.concepts[concept] = ConceptKnowledge(
                concept=concept,
                confidence=0.3 if understood else 0.1,
                exposure_count=1,
                first_seen=now,
                last_reviewed=now,
                correct_answers=1 if understood else 0,
                total_answers=1,
                next_review=now + timedelta(days=1)
            )
        else:
            ck = profile.concepts[concept]
            ck.exposure_count += 1
            ck.last_reviewed = now
            
            if understood:
                ck.correct_answers += 1
                # Increase confidence, with diminishing returns
                ck.confidence = min(1.0, ck.confidence + 0.1 * (1 - ck.confidence))
            else:
                # Decrease confidence
                ck.confidence = max(0.1, ck.confidence * 0.9)
            
            ck.total_answers += 1
            
            # Update spaced repetition schedule (SM-2 algorithm)
            self._update_spaced_repetition(ck, understood)
        
        self.save_profile(user_id)
    
    def _update_spaced_repetition(self, concept: ConceptKnowledge, correct: bool):
        """Update spaced repetition schedule using SM-2 algorithm."""
        if correct:
            if concept.interval_days == 1:
                concept.interval_days = 6
            else:
                concept.interval_days = int(concept.interval_days * concept.ease_factor)
            
            concept.ease_factor = max(1.3, concept.ease_factor + 0.1)
        else:
            concept.interval_days = 1
            concept.ease_factor = max(1.3, concept.ease_factor - 0.2)
        
        concept.next_review = datetime.now() + timedelta(days=concept.interval_days)
    
    def get_knowledge_level(self, user_id: str, topic: str) -> float:
        """Get user's knowledge level for a topic (0-1)."""
        profile = self.get_or_create_profile(user_id)
        
        # Find related concepts
        related_concepts = []
        topic_lower = topic.lower()
        
        for concept_name, concept_knowledge in profile.concepts.items():
            if topic_lower in concept_name.lower() or concept_name.lower() in topic_lower:
                related_concepts.append(concept_knowledge.confidence)
        
        if not related_concepts:
            return 0.0
        
        return sum(related_concepts) / len(related_concepts)
    
    def adapt_explanation(
        self,
        user_id: str,
        paper_abstract: str,
        original_explanation: str,
        paper_concepts: List[str]
    ) -> AdaptedExplanation:
        """
        Adapt an explanation based on user's knowledge profile.
        
        Args:
            user_id: User ID
            paper_abstract: Paper abstract for context
            original_explanation: Original explanation text
            paper_concepts: Key concepts in the paper
            
        Returns:
            AdaptedExplanation tailored to user's level
        """
        profile = self.get_or_create_profile(user_id)
        
        # Categorize concepts by user's understanding
        known_concepts = []
        unknown_concepts = []
        
        for concept in paper_concepts:
            if concept in profile.concepts and profile.concepts[concept].confidence >= 0.5:
                known_concepts.append(concept)
            else:
                unknown_concepts.append(concept)
        
        # Determine appropriate complexity
        overall_knowledge = profile.overall_mastery
        
        if overall_knowledge >= 0.7:
            adapted_complexity = "expert"
        elif overall_knowledge >= 0.4:
            adapted_complexity = "student"
        else:
            adapted_complexity = "eli5"
        
        # Adapt the explanation
        adapted_content = self._adapt_content(
            original_explanation,
            known_concepts,
            unknown_concepts,
            adapted_complexity
        )
        
        # Suggest followup based on unknown concepts
        suggested_followup = unknown_concepts[:5]
        
        return AdaptedExplanation(
            original_complexity=profile.preferred_complexity,
            adapted_complexity=adapted_complexity,
            content=adapted_content,
            prerequisites_assumed=known_concepts[:5],
            concepts_explained=unknown_concepts[:5],
            suggested_followup=suggested_followup
        )
    
    def _adapt_content(
        self,
        content: str,
        known: List[str],
        unknown: List[str],
        complexity: str
    ) -> str:
        """Adapt content based on known/unknown concepts and complexity."""
        adapted = content
        
        # Add explanations for unknown concepts
        if unknown and complexity != "expert":
            concept_notes = "\n\n**Key Concepts Explained:**\n"
            for concept in unknown[:3]:
                concept_notes += f"- **{concept}**: A fundamental concept in this area\n"
            adapted += concept_notes
        
        # Add complexity-appropriate framing
        if complexity == "eli5":
            adapted = "**Simple Explanation:**\n\n" + adapted
            adapted += "\n\n*Think of it like...*"
        elif complexity == "student":
            adapted = "**Detailed Explanation:**\n\n" + adapted
        
        return adapted
    
    def get_spaced_repetition_items(
        self,
        user_id: str,
        limit: int = 10
    ) -> List[SpacedRepetitionItem]:
        """Get concepts due for review using spaced repetition."""
        profile = self.get_or_create_profile(user_id)
        now = datetime.now()
        
        due_items = []
        
        for concept_name, concept in profile.concepts.items():
            if concept.next_review <= now:
                # Calculate priority based on overdue time and confidence
                days_overdue = (now - concept.next_review).days
                priority = days_overdue + (1 - concept.confidence)
                
                due_items.append(SpacedRepetitionItem(
                    concept=concept_name,
                    due_date=concept.next_review,
                    priority=priority,
                    source_papers=[]
                ))
        
        # Sort by priority (highest first)
        due_items.sort(key=lambda x: x.priority, reverse=True)
        
        return due_items[:limit]
    
    def record_reading_session(
        self,
        user_id: str,
        paper_id: str,
        paper_title: str,
        sections_read: List[str],
        time_per_section: Dict[str, int],
        concepts: List[str]
    ) -> ReadingSession:
        """Record a reading session."""
        profile = self.get_or_create_profile(user_id)
        
        session = ReadingSession(
            paper_id=paper_id,
            paper_title=paper_title,
            started_at=datetime.now(),
            ended_at=datetime.now(),
            sections_read=sections_read,
            time_per_section=time_per_section,
            concepts_encountered=concepts,
            questions_answered=0
        )
        
        profile.reading_history.append(session)
        profile.total_papers_read += 1
        profile.total_time_reading += sum(time_per_section.values()) // 60
        
        # Track concepts encountered
        for concept in concepts:
            self.track_concept(user_id, concept, understood=True)
        
        self.save_profile(user_id)
        return session
    
    def record_quiz_result(
        self,
        user_id: str,
        paper_id: str,
        concept: str,
        question: str,
        user_answer: str,
        correct: bool,
        difficulty: int = 3
    ) -> QuizResult:
        """Record a quiz result."""
        profile = self.get_or_create_profile(user_id)
        
        result = QuizResult(
            paper_id=paper_id,
            concept=concept,
            question=question,
            user_answer=user_answer,
            correct=correct,
            timestamp=datetime.now(),
            difficulty=difficulty
        )
        
        profile.quiz_results.append(result)
        
        # Update concept knowledge
        self.track_concept(user_id, concept, understood=correct)
        
        self.save_profile(user_id)
        return result
    
    def get_reading_analytics(self, user_id: str) -> Dict[str, Any]:
        """Get reading analytics for a user."""
        profile = self.get_or_create_profile(user_id)
        
        # Calculate analytics
        total_sessions = len(profile.reading_history)
        
        # Topics by frequency
        topic_counts: Dict[str, int] = {}
        for session in profile.reading_history:
            for concept in session.concepts_encountered:
                topic_counts[concept] = topic_counts.get(concept, 0) + 1
        
        top_topics = sorted(topic_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        # Quiz performance
        if profile.quiz_results:
            quiz_accuracy = sum(1 for q in profile.quiz_results if q.correct) / len(profile.quiz_results)
        else:
            quiz_accuracy = 0.0
        
        # Mastery distribution
        mastery_dist = {level.value: 0 for level in MasteryLevel}
        for concept in profile.concepts.values():
            mastery_dist[concept.mastery_level.value] += 1
        
        return {
            "user_id": user_id,
            "total_papers_read": profile.total_papers_read,
            "total_reading_time_hours": profile.total_time_reading / 60,
            "total_sessions": total_sessions,
            "concepts_learned": len(profile.concepts),
            "overall_mastery": profile.overall_mastery,
            "quiz_accuracy": quiz_accuracy,
            "top_topics": [{"topic": t, "count": c} for t, c in top_topics],
            "mastery_distribution": mastery_dist,
            "interests": profile.interests,
            "expertise_areas": profile.expertise_areas
        }
    
    def recommend_papers(
        self,
        user_id: str,
        available_papers: List[Dict],
        limit: int = 5
    ) -> List[PaperRecommendation]:
        """
        Recommend papers based on user profile.
        
        Args:
            user_id: User ID
            available_papers: List of papers with title, abstract, concepts
            limit: Maximum recommendations
            
        Returns:
            List of paper recommendations
        """
        profile = self.get_or_create_profile(user_id)
        recommendations = []
        
        # Papers user has already read
        read_papers = {s.paper_id for s in profile.reading_history}
        
        for paper in available_papers:
            paper_id = paper.get("id", "")
            
            # Skip already read
            if paper_id in read_papers:
                continue
            
            # Calculate relevance to interests
            paper_text = f"{paper.get('title', '')} {paper.get('abstract', '')}".lower()
            interest_score = sum(1 for i in profile.interests if i.lower() in paper_text)
            
            # Calculate difficulty match
            paper_concepts = paper.get("concepts", [])
            known_count = sum(1 for c in paper_concepts if c in profile.concepts)
            
            if paper_concepts:
                difficulty_match = known_count / len(paper_concepts)
            else:
                difficulty_match = 0.5
            
            # Ideal is ~50% known concepts (challenging but not overwhelming)
            difficulty_score = 1 - abs(0.5 - difficulty_match)
            
            # Concepts to learn
            concepts_to_learn = [c for c in paper_concepts if c not in profile.concepts]
            
            # Combined score
            relevance = 0.6 * interest_score + 0.4 * difficulty_score
            
            if relevance > 0:
                reason = self._generate_recommendation_reason(
                    paper, profile, interest_score, difficulty_match
                )
                
                recommendations.append(PaperRecommendation(
                    paper_id=paper_id,
                    paper_title=paper.get("title", "Unknown"),
                    reason=reason,
                    relevance_score=relevance,
                    difficulty_match=difficulty_match,
                    concepts_to_learn=concepts_to_learn[:5]
                ))
        
        # Sort by relevance
        recommendations.sort(key=lambda x: x.relevance_score, reverse=True)
        
        return recommendations[:limit]
    
    def _generate_recommendation_reason(
        self,
        paper: Dict,
        profile: UserKnowledgeProfile,
        interest_score: float,
        difficulty_match: float
    ) -> str:
        """Generate a human-readable recommendation reason."""
        reasons = []
        
        if interest_score > 0:
            matching_interests = [i for i in profile.interests 
                                 if i.lower() in paper.get("title", "").lower()]
            if matching_interests:
                reasons.append(f"Matches your interest in {matching_interests[0]}")
        
        if difficulty_match > 0.4 and difficulty_match < 0.7:
            reasons.append("Good balance of new and familiar concepts")
        elif difficulty_match >= 0.7:
            reasons.append("Builds on concepts you already know")
        
        if not reasons:
            reasons.append("Expands your knowledge in new areas")
        
        return ". ".join(reasons)
    
    def update_interests(self, user_id: str, interests: List[str]):
        """Update user's interests."""
        profile = self.get_or_create_profile(user_id)
        profile.interests = interests
        self.save_profile(user_id)
    
    def update_expertise(self, user_id: str, areas: List[str]):
        """Update user's expertise areas."""
        profile = self.get_or_create_profile(user_id)
        profile.expertise_areas = areas
        self.save_profile(user_id)

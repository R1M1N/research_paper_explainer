"""
Tests for TeachingAgent - Pedagogical Explanation Engine.
"""

import pytest
from backend.agents.teaching_agent import (
    TeachingAgent,
    ScaffoldLevel,
    ExplanationMode,
    QuestionLevel,
    Analogy,
    ConceptChunk,
    ComprehensionQuestion,
)


class TestTeachingAgent:
    """Test suite for TeachingAgent."""
    
    @pytest.fixture
    def agent(self):
        """Create TeachingAgent instance."""
        return TeachingAgent()
    
    # ============== ANALOGIES ==============
    
    def test_common_analogies_exist(self, agent):
        """Test that common ML analogies are defined."""
        assert len(agent.COMMON_ANALOGIES) >= 10
        assert "neural network" in agent.COMMON_ANALOGIES
        assert "gradient descent" in agent.COMMON_ANALOGIES
        assert "attention" in agent.COMMON_ANALOGIES
    
    def test_generate_analogies_returns_list(self, agent, mock_paper):
        """Test that generate_analogies returns a list of Analogy objects."""
        analogies = agent.generate_analogies(mock_paper)
        
        assert isinstance(analogies, list)
        for analogy in analogies:
            assert isinstance(analogy, Analogy)
            assert analogy.concept
            assert analogy.analogy
    
    def test_generate_analogies_with_specific_concepts(self, agent, mock_paper):
        """Test generating analogies for specific concepts."""
        concepts = ["attention", "transformer"]
        analogies = agent.generate_analogies(mock_paper, concepts)
        
        assert len(analogies) > 0
    
    # ============== SCAFFOLDING ==============
    
    def test_scaffold_levels(self):
        """Test scaffold level enum values."""
        assert ScaffoldLevel.VOCABULARY.value == 0
        assert ScaffoldLevel.BASIC.value == 1
        assert ScaffoldLevel.EXPANDED.value == 2
        assert ScaffoldLevel.COMPLETE.value == 3
        assert ScaffoldLevel.MASTERY.value == 4
    
    def test_scaffold_explanation_returns_result(self, agent, mock_paper):
        """Test scaffolded explanation generation."""
        result = agent.scaffold_explanation(mock_paper, ScaffoldLevel.BASIC)
        
        assert result is not None
        assert hasattr(result, 'level')
        assert hasattr(result, 'content')
    
    # ============== CHUNKING ==============
    
    def test_chunk_concepts_returns_list(self, agent, mock_paper):
        """Test concept chunking."""
        chunks = agent.chunk_concepts(mock_paper)
        
        assert isinstance(chunks, list)
        for chunk in chunks:
            assert isinstance(chunk, ConceptChunk)
            assert chunk.concept
            assert chunk.explanation
    
    # ============== ELI5 ==============
    
    def test_eli5_explanation(self, agent, mock_paper):
        """Test ELI5 explanation generation."""
        result = agent.explain_eli5(mock_paper)
        
        assert result is not None
        assert hasattr(result, 'summary')
        # ELI5 should use simple language
    
    # ============== QUESTIONS ==============
    
    def test_question_levels(self):
        """Test question level enum values."""
        assert QuestionLevel.RECALL.value == "recall"
        assert QuestionLevel.UNDERSTANDING.value == "understanding"
        assert QuestionLevel.APPLICATION.value == "application"
    
    def test_generate_questions(self, agent, mock_paper):
        """Test comprehension question generation."""
        questions = agent.generate_questions(mock_paper)
        
        assert isinstance(questions, list)
        for q in questions:
            assert isinstance(q, ComprehensionQuestion)
            assert q.question
            assert q.level
    
    def test_generate_questions_by_level(self, agent, mock_paper):
        """Test filtering questions by level."""
        questions = agent.generate_questions(mock_paper, QuestionLevel.RECALL)
        
        for q in questions:
            assert q.level == QuestionLevel.RECALL
    
    # ============== LEARNING PATH ==============
    
    def test_generate_learning_path(self, agent, mock_paper):
        """Test learning path generation."""
        path = agent.generate_learning_path(mock_paper)
        
        assert path is not None
        assert hasattr(path, 'steps')
        assert len(path.steps) > 0
    
    # ============== PREREQUISITES ==============
    
    def test_identify_prerequisites(self, agent, mock_paper):
        """Test prerequisite identification."""
        prereqs = agent.identify_prerequisites(mock_paper)
        
        assert isinstance(prereqs, list)
    
    # ============== FEYNMAN ==============
    
    def test_validate_feynman(self, agent, mock_paper):
        """Test Feynman technique validation."""
        result = agent.validate_feynman(mock_paper)
        
        assert result is not None
        assert hasattr(result, 'simplified_explanation')
    
    def test_validate_feynman_with_user_explanation(self, agent, mock_paper):
        """Test Feynman validation with user-provided explanation."""
        user_explanation = "This paper is about attention mechanisms in neural networks."
        result = agent.validate_feynman(mock_paper, user_explanation)
        
        assert result is not None


class TestExplanationMode:
    """Test ExplanationMode enum."""
    
    def test_modes_exist(self):
        """Test that all explanation modes are defined."""
        assert ExplanationMode.VISUAL.value == "visual"
        assert ExplanationMode.VERBAL.value == "verbal"
        assert ExplanationMode.KINESTHETIC.value == "kinesthetic"

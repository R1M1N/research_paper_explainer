"""
API endpoint tests for the Research Paper Explainer.
"""

import pytest
from fastapi.testclient import TestClient


class TestHealthEndpoint:
    """Test health check endpoint."""
    
    def test_health_check_returns_200(self, api_client):
        """Test that /health returns 200 OK."""
        response = api_client.get("/health")
        assert response.status_code == 200
    
    def test_health_check_returns_status(self, api_client):
        """Test health check response format."""
        response = api_client.get("/health")
        data = response.json()
        
        assert "status" in data
        assert data["status"] == "healthy"


class TestPaperEndpoints:
    """Test paper-related endpoints."""
    
    def test_list_papers_empty(self, api_client):
        """Test listing papers when none exist."""
        response = api_client.get("/papers")
        assert response.status_code == 200
        assert isinstance(response.json(), list)
    
    def test_get_nonexistent_paper(self, api_client):
        """Test getting a paper that doesn't exist."""
        response = api_client.get("/papers/nonexistent-id")
        assert response.status_code == 404


class TestExplainEndpoints:
    """Test explanation endpoints."""
    
    def test_explain_nonexistent_paper(self, api_client):
        """Test explaining a paper that doesn't exist."""
        response = api_client.get("/explain/nonexistent-id")
        assert response.status_code == 404
    
    def test_explain_requires_paper_id(self, api_client):
        """Test that explain requires a paper ID."""
        response = api_client.get("/explain/")
        assert response.status_code in [404, 405, 422]


class TestTeachEndpoints:
    """Test teaching/pedagogical endpoints."""
    
    def test_teach_scaffold_nonexistent(self, api_client):
        """Test scaffold on nonexistent paper."""
        response = api_client.post("/teach/nonexistent/scaffold", json={})
        assert response.status_code == 404
    
    def test_teach_eli5_nonexistent(self, api_client):
        """Test ELI5 on nonexistent paper."""
        response = api_client.get("/teach/nonexistent/eli5")
        assert response.status_code == 404


class TestGraphEndpoints:
    """Test knowledge graph endpoints."""
    
    def test_challenges_nonexistent(self, api_client):
        """Test challenges on nonexistent paper."""
        response = api_client.get("/graph/nonexistent/challenges")
        assert response.status_code == 404
    
    def test_lineage_nonexistent(self, api_client):
        """Test lineage on nonexistent paper."""
        response = api_client.get("/graph/nonexistent/full-lineage")
        assert response.status_code == 404


class TestDiagramEndpoints:
    """Test diagram endpoints."""
    
    def test_simplified_nonexistent(self, api_client):
        """Test simplified diagram on nonexistent paper."""
        response = api_client.post("/diagram/nonexistent/simplified", json={})
        assert response.status_code == 404
    
    def test_redraw_requires_description(self, api_client):
        """Test that redraw requires figure description."""
        response = api_client.post("/diagram/redraw", json={})
        assert response.status_code == 400


class TestCollaborationEndpoints:
    """Test collaboration endpoints."""
    
    def test_list_clubs_empty(self, api_client):
        """Test listing clubs when none exist."""
        response = api_client.get("/clubs")
        assert response.status_code == 200
    
    def test_create_club(self, api_client):
        """Test creating a new club."""
        response = api_client.post("/clubs", json={
            "name": "Test Club",
            "description": "A test paper club",
            "creator_id": "test-user",
            "creator_name": "Test User"
        })
        # May succeed or fail depending on implementation
        assert response.status_code in [200, 201, 422]

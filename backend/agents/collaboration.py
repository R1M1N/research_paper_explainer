"""
Collaboration Agent - Collaborative Paper Reading Features

Features for team-based paper reading:
- Paper clubs: Shared reading lists with notes
- Discussion threads per paper/section
- Expert annotations from domain specialists
"""

import logging
import json
import uuid
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path
from enum import Enum

from .base import BaseAgent, AgentResponse
from ..models import Paper

logger = logging.getLogger(__name__)


class UserRole(Enum):
    """User roles in collaborative features"""
    MEMBER = "member"
    MODERATOR = "moderator"
    EXPERT = "expert"
    ADMIN = "admin"


@dataclass
class ClubMember:
    """Member of a paper club"""
    user_id: str
    username: str
    role: UserRole
    joined_at: datetime
    expertise: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "user_id": self.user_id,
            "username": self.username,
            "role": self.role.value,
            "joined_at": self.joined_at.isoformat(),
            "expertise": self.expertise
        }


@dataclass
class ReadingListItem:
    """Item in a paper club reading list"""
    paper_id: str
    paper_title: str
    added_by: str
    added_at: datetime
    status: str  # "pending", "reading", "completed"
    notes: str
    priority: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "paper_id": self.paper_id,
            "paper_title": self.paper_title,
            "added_by": self.added_by,
            "added_at": self.added_at.isoformat(),
            "status": self.status,
            "notes": self.notes,
            "priority": self.priority
        }


@dataclass
class PaperClub:
    """A paper reading club"""
    club_id: str
    name: str
    description: str
    created_by: str
    created_at: datetime
    members: List[ClubMember]
    reading_list: List[ReadingListItem]
    is_private: bool
    tags: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "club_id": self.club_id,
            "name": self.name,
            "description": self.description,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
            "members": [m.to_dict() for m in self.members],
            "member_count": len(self.members),
            "reading_list": [r.to_dict() for r in self.reading_list],
            "paper_count": len(self.reading_list),
            "is_private": self.is_private,
            "tags": self.tags
        }


@dataclass
class DiscussionReply:
    """Reply in a discussion thread"""
    reply_id: str
    author_id: str
    author_name: str
    content: str
    created_at: datetime
    likes: int
    is_expert: bool
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "reply_id": self.reply_id,
            "author_id": self.author_id,
            "author_name": self.author_name,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "likes": self.likes,
            "is_expert": self.is_expert
        }


@dataclass
class DiscussionThread:
    """Discussion thread for a paper or section"""
    thread_id: str
    paper_id: str
    section: Optional[str]  # None for paper-level
    title: str
    author_id: str
    author_name: str
    content: str
    created_at: datetime
    replies: List[DiscussionReply]
    likes: int
    is_resolved: bool
    tags: List[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "thread_id": self.thread_id,
            "paper_id": self.paper_id,
            "section": self.section,
            "title": self.title,
            "author_id": self.author_id,
            "author_name": self.author_name,
            "content": self.content,
            "created_at": self.created_at.isoformat(),
            "replies": [r.to_dict() for r in self.replies],
            "reply_count": len(self.replies),
            "likes": self.likes,
            "is_resolved": self.is_resolved,
            "tags": self.tags
        }


@dataclass
class ExpertAnnotation:
    """Annotation from a domain expert"""
    annotation_id: str
    paper_id: str
    expert_id: str
    expert_name: str
    expert_affiliation: str
    expertise_areas: List[str]
    section: Optional[str]
    text_selection: str
    start_offset: int
    end_offset: int
    annotation: str
    annotation_type: str  # "clarification", "critique", "extension", "correction"
    created_at: datetime
    verified: bool
    helpful_votes: int
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "annotation_id": self.annotation_id,
            "paper_id": self.paper_id,
            "expert_id": self.expert_id,
            "expert_name": self.expert_name,
            "expert_affiliation": self.expert_affiliation,
            "expertise_areas": self.expertise_areas,
            "section": self.section,
            "text_selection": self.text_selection[:100] + "..." if len(self.text_selection) > 100 else self.text_selection,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "annotation": self.annotation,
            "annotation_type": self.annotation_type,
            "created_at": self.created_at.isoformat(),
            "verified": self.verified,
            "helpful_votes": self.helpful_votes
        }


class CollaborationAgent(BaseAgent):
    """
    Agent for collaborative paper reading features.
    
    Features:
    - Paper clubs (shared reading lists)
    - Discussion threads
    - Expert annotations
    """
    
    def __init__(self, data_dir: str = "data/collaboration"):
        super().__init__(name="CollaborationAgent")
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Storage files
        self.clubs_file = self.data_dir / "clubs.json"
        self.discussions_file = self.data_dir / "discussions.json"
        self.annotations_file = self.data_dir / "expert_annotations.json"
        
        # Initialize storage
        self._init_storage()
    
    def _init_storage(self):
        """Initialize storage files if they don't exist"""
        for file in [self.clubs_file, self.discussions_file, self.annotations_file]:
            if not file.exists():
                with open(file, 'w') as f:
                    json.dump({}, f)
    
    # ===== Paper Clubs =====
    
    def create_club(
        self,
        name: str,
        description: str,
        created_by: str,
        is_private: bool = False,
        tags: List[str] = None
    ) -> PaperClub:
        """Create a new paper club"""
        club_id = str(uuid.uuid4())[:8]
        
        founder = ClubMember(
            user_id=created_by,
            username=created_by,
            role=UserRole.ADMIN,
            joined_at=datetime.now(),
            expertise=[]
        )
        
        club = PaperClub(
            club_id=club_id,
            name=name,
            description=description,
            created_by=created_by,
            created_at=datetime.now(),
            members=[founder],
            reading_list=[],
            is_private=is_private,
            tags=tags or []
        )
        
        self._save_club(club)
        return club
    
    def get_club(self, club_id: str) -> Optional[PaperClub]:
        """Get a paper club by ID"""
        clubs = self._load_clubs()
        if club_id in clubs:
            return self._dict_to_club(clubs[club_id])
        return None
    
    def list_clubs(self, user_id: str = None) -> List[PaperClub]:
        """List all paper clubs (or those for a specific user)"""
        clubs = self._load_clubs()
        result = []
        
        for club_data in clubs.values():
            club = self._dict_to_club(club_data)
            if user_id:
                if any(m.user_id == user_id for m in club.members):
                    result.append(club)
            elif not club.is_private:
                result.append(club)
        
        return result
    
    def add_paper_to_club(
        self,
        club_id: str,
        paper_id: str,
        paper_title: str,
        added_by: str,
        notes: str = "",
        priority: int = 1
    ) -> Optional[ReadingListItem]:
        """Add a paper to club's reading list"""
        club = self.get_club(club_id)
        if not club:
            return None
        
        item = ReadingListItem(
            paper_id=paper_id,
            paper_title=paper_title,
            added_by=added_by,
            added_at=datetime.now(),
            status="pending",
            notes=notes,
            priority=priority
        )
        
        club.reading_list.append(item)
        self._save_club(club)
        return item
    
    def join_club(self, club_id: str, user_id: str, username: str) -> bool:
        """Join a paper club"""
        club = self.get_club(club_id)
        if not club:
            return False
        
        # Check if already a member
        if any(m.user_id == user_id for m in club.members):
            return True
        
        member = ClubMember(
            user_id=user_id,
            username=username,
            role=UserRole.MEMBER,
            joined_at=datetime.now(),
            expertise=[]
        )
        
        club.members.append(member)
        self._save_club(club)
        return True
    
    # ===== Discussion Threads =====
    
    def create_thread(
        self,
        paper_id: str,
        title: str,
        content: str,
        author_id: str,
        author_name: str,
        section: str = None,
        tags: List[str] = None
    ) -> DiscussionThread:
        """Create a discussion thread"""
        thread_id = str(uuid.uuid4())[:8]
        
        thread = DiscussionThread(
            thread_id=thread_id,
            paper_id=paper_id,
            section=section,
            title=title,
            author_id=author_id,
            author_name=author_name,
            content=content,
            created_at=datetime.now(),
            replies=[],
            likes=0,
            is_resolved=False,
            tags=tags or []
        )
        
        self._save_thread(thread)
        return thread
    
    def get_threads(self, paper_id: str, section: str = None) -> List[DiscussionThread]:
        """Get discussion threads for a paper"""
        discussions = self._load_discussions()
        result = []
        
        for thread_data in discussions.values():
            if thread_data["paper_id"] == paper_id:
                if section is None or thread_data.get("section") == section:
                    result.append(self._dict_to_thread(thread_data))
        
        return sorted(result, key=lambda t: t.created_at, reverse=True)
    
    def add_reply(
        self,
        thread_id: str,
        author_id: str,
        author_name: str,
        content: str,
        is_expert: bool = False
    ) -> Optional[DiscussionReply]:
        """Add a reply to a thread"""
        discussions = self._load_discussions()
        
        if thread_id not in discussions:
            return None
        
        reply = DiscussionReply(
            reply_id=str(uuid.uuid4())[:8],
            author_id=author_id,
            author_name=author_name,
            content=content,
            created_at=datetime.now(),
            likes=0,
            is_expert=is_expert
        )
        
        discussions[thread_id]["replies"].append(reply.to_dict())
        self._save_discussions(discussions)
        return reply
    
    # ===== Expert Annotations =====
    
    def add_expert_annotation(
        self,
        paper_id: str,
        expert_id: str,
        expert_name: str,
        expert_affiliation: str,
        expertise_areas: List[str],
        text_selection: str,
        start_offset: int,
        end_offset: int,
        annotation: str,
        annotation_type: str,
        section: str = None
    ) -> ExpertAnnotation:
        """Add an expert annotation"""
        ann = ExpertAnnotation(
            annotation_id=str(uuid.uuid4())[:8],
            paper_id=paper_id,
            expert_id=expert_id,
            expert_name=expert_name,
            expert_affiliation=expert_affiliation,
            expertise_areas=expertise_areas,
            section=section,
            text_selection=text_selection,
            start_offset=start_offset,
            end_offset=end_offset,
            annotation=annotation,
            annotation_type=annotation_type,
            created_at=datetime.now(),
            verified=False,
            helpful_votes=0
        )
        
        self._save_expert_annotation(ann)
        return ann
    
    def get_expert_annotations(
        self,
        paper_id: str,
        section: str = None
    ) -> List[ExpertAnnotation]:
        """Get expert annotations for a paper"""
        annotations = self._load_expert_annotations()
        result = []
        
        for ann_data in annotations.values():
            if ann_data["paper_id"] == paper_id:
                if section is None or ann_data.get("section") == section:
                    result.append(self._dict_to_annotation(ann_data))
        
        return sorted(result, key=lambda a: a.helpful_votes, reverse=True)
    
    def verify_annotation(self, annotation_id: str) -> bool:
        """Verify an expert annotation (admin action)"""
        annotations = self._load_expert_annotations()
        
        if annotation_id in annotations:
            annotations[annotation_id]["verified"] = True
            self._save_expert_annotations(annotations)
            return True
        return False
    
    def vote_annotation(self, annotation_id: str, helpful: bool = True) -> bool:
        """Vote on an annotation's helpfulness"""
        annotations = self._load_expert_annotations()
        
        if annotation_id in annotations:
            if helpful:
                annotations[annotation_id]["helpful_votes"] += 1
            else:
                annotations[annotation_id]["helpful_votes"] = max(0, annotations[annotation_id]["helpful_votes"] - 1)
            self._save_expert_annotations(annotations)
            return True
        return False
    
    # ===== Storage Helpers =====
    
    def _load_clubs(self) -> Dict:
        with open(self.clubs_file, 'r') as f:
            return json.load(f)
    
    def _save_club(self, club: PaperClub):
        clubs = self._load_clubs()
        clubs[club.club_id] = club.to_dict()
        with open(self.clubs_file, 'w') as f:
            json.dump(clubs, f, indent=2, default=str)
    
    def _load_discussions(self) -> Dict:
        with open(self.discussions_file, 'r') as f:
            return json.load(f)
    
    def _save_thread(self, thread: DiscussionThread):
        discussions = self._load_discussions()
        discussions[thread.thread_id] = thread.to_dict()
        self._save_discussions(discussions)
    
    def _save_discussions(self, discussions: Dict):
        with open(self.discussions_file, 'w') as f:
            json.dump(discussions, f, indent=2, default=str)
    
    def _load_expert_annotations(self) -> Dict:
        with open(self.annotations_file, 'r') as f:
            return json.load(f)
    
    def _save_expert_annotation(self, ann: ExpertAnnotation):
        annotations = self._load_expert_annotations()
        annotations[ann.annotation_id] = ann.to_dict()
        self._save_expert_annotations(annotations)
    
    def _save_expert_annotations(self, annotations: Dict):
        with open(self.annotations_file, 'w') as f:
            json.dump(annotations, f, indent=2, default=str)
    
    def _dict_to_club(self, data: Dict) -> PaperClub:
        members = [ClubMember(
            user_id=m["user_id"],
            username=m["username"],
            role=UserRole(m["role"]),
            joined_at=datetime.fromisoformat(m["joined_at"]) if isinstance(m["joined_at"], str) else m["joined_at"],
            expertise=m.get("expertise", [])
        ) for m in data.get("members", [])]
        
        reading_list = [ReadingListItem(
            paper_id=r["paper_id"],
            paper_title=r["paper_title"],
            added_by=r["added_by"],
            added_at=datetime.fromisoformat(r["added_at"]) if isinstance(r["added_at"], str) else r["added_at"],
            status=r["status"],
            notes=r.get("notes", ""),
            priority=r.get("priority", 1)
        ) for r in data.get("reading_list", [])]
        
        return PaperClub(
            club_id=data["club_id"],
            name=data["name"],
            description=data["description"],
            created_by=data["created_by"],
            created_at=datetime.fromisoformat(data["created_at"]) if isinstance(data["created_at"], str) else data["created_at"],
            members=members,
            reading_list=reading_list,
            is_private=data.get("is_private", False),
            tags=data.get("tags", [])
        )
    
    def _dict_to_thread(self, data: Dict) -> DiscussionThread:
        replies = [DiscussionReply(
            reply_id=r["reply_id"],
            author_id=r["author_id"],
            author_name=r["author_name"],
            content=r["content"],
            created_at=datetime.fromisoformat(r["created_at"]) if isinstance(r["created_at"], str) else r["created_at"],
            likes=r.get("likes", 0),
            is_expert=r.get("is_expert", False)
        ) for r in data.get("replies", [])]
        
        return DiscussionThread(
            thread_id=data["thread_id"],
            paper_id=data["paper_id"],
            section=data.get("section"),
            title=data["title"],
            author_id=data["author_id"],
            author_name=data["author_name"],
            content=data["content"],
            created_at=datetime.fromisoformat(data["created_at"]) if isinstance(data["created_at"], str) else data["created_at"],
            replies=replies,
            likes=data.get("likes", 0),
            is_resolved=data.get("is_resolved", False),
            tags=data.get("tags", [])
        )
    
    def _dict_to_annotation(self, data: Dict) -> ExpertAnnotation:
        return ExpertAnnotation(
            annotation_id=data["annotation_id"],
            paper_id=data["paper_id"],
            expert_id=data["expert_id"],
            expert_name=data["expert_name"],
            expert_affiliation=data["expert_affiliation"],
            expertise_areas=data.get("expertise_areas", []),
            section=data.get("section"),
            text_selection=data["text_selection"],
            start_offset=data["start_offset"],
            end_offset=data["end_offset"],
            annotation=data["annotation"],
            annotation_type=data["annotation_type"],
            created_at=datetime.fromisoformat(data["created_at"]) if isinstance(data["created_at"], str) else data["created_at"],
            verified=data.get("verified", False),
            helpful_votes=data.get("helpful_votes", 0)
        )
    
    def process(self, paper: Paper, action: str = "list_threads") -> AgentResponse:
        """Process collaboration request"""
        try:
            if action == "list_threads":
                threads = self.get_threads(paper.id)
                return AgentResponse(
                    content=f"Found {len(threads)} discussion threads",
                    metadata={"threads": [t.to_dict() for t in threads]},
                    sources=[paper.title],
                    confidence=1.0
                )
            elif action == "list_annotations":
                annotations = self.get_expert_annotations(paper.id)
                return AgentResponse(
                    content=f"Found {len(annotations)} expert annotations",
                    metadata={"annotations": [a.to_dict() for a in annotations]},
                    sources=[paper.title],
                    confidence=1.0
                )
            else:
                return AgentResponse(
                    content=f"Unknown action: {action}",
                    metadata={},
                    sources=[],
                    confidence=0.0
                )
        except Exception as e:
            logger.error(f"Collaboration action failed: {e}")
            return AgentResponse(
                content=str(e),
                metadata={"error": str(e)},
                sources=[],
                confidence=0.0
            )

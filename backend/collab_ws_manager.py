"""
Real-Time Collaboration Manager - Phase 18

WebSocket-based collaboration with:
- Presence tracking (who's viewing what)
- Live cursor positions
- Annotation synchronization
- Comment notifications
- Version history
"""

from dataclasses import dataclass, field
from typing import Dict, List, Set, Optional, Any
from datetime import datetime
from enum import Enum
import json
import asyncio
from collections import defaultdict


class CollabEventType(Enum):
    """Types of collaboration events."""
    USER_JOIN = "user_join"
    USER_LEAVE = "user_leave"
    CURSOR_MOVE = "cursor_move"
    ANNOTATION_ADD = "annotation_add"
    ANNOTATION_UPDATE = "annotation_update"
    ANNOTATION_DELETE = "annotation_delete"
    COMMENT_ADD = "comment_add"
    SELECTION_CHANGE = "selection_change"
    SCROLL_POSITION = "scroll_position"


@dataclass
class CursorPosition:
    """User's cursor position in a paper."""
    user_id: str
    user_name: str
    user_color: str
    section: str
    offset: int  # Character offset within section
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "user_color": self.user_color,
            "section": self.section,
            "offset": self.offset,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class UserPresence:
    """User's presence in a paper session."""
    user_id: str
    user_name: str
    user_color: str
    joined_at: datetime
    last_active: datetime
    current_section: str = ""
    scroll_position: float = 0.0
    is_typing: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "user_id": self.user_id,
            "user_name": self.user_name,
            "user_color": self.user_color,
            "joined_at": self.joined_at.isoformat(),
            "last_active": self.last_active.isoformat(),
            "current_section": self.current_section,
            "scroll_position": self.scroll_position,
            "is_typing": self.is_typing
        }


@dataclass
class CollabAnnotation:
    """A collaborative annotation with history."""
    id: str
    paper_id: str
    user_id: str
    user_name: str
    content: str
    section: str
    start_offset: int
    end_offset: int
    created_at: datetime
    updated_at: datetime
    replies: List[Dict] = field(default_factory=list)
    resolved: bool = False
    
    def to_dict(self) -> Dict:
        return {
            "id": self.id,
            "paper_id": self.paper_id,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "content": self.content,
            "section": self.section,
            "start_offset": self.start_offset,
            "end_offset": self.end_offset,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "replies": self.replies,
            "resolved": self.resolved
        }


@dataclass
class CollabEvent:
    """A collaboration event for broadcasting."""
    event_type: CollabEventType
    paper_id: str
    user_id: str
    data: Dict
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict:
        return {
            "event_type": self.event_type.value,
            "paper_id": self.paper_id,
            "user_id": self.user_id,
            "data": self.data,
            "timestamp": self.timestamp.isoformat()
        }


@dataclass
class VersionEntry:
    """Entry in version history."""
    version: int
    user_id: str
    user_name: str
    change_type: str
    change_summary: str
    timestamp: datetime
    data_snapshot: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            "version": self.version,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "change_type": self.change_type,
            "change_summary": self.change_summary,
            "timestamp": self.timestamp.isoformat()
        }


class CollaborationWSManager:
    """
    Manages real-time collaboration via WebSockets.
    
    Features:
    - Track user presence per paper
    - Broadcast cursor positions
    - Sync annotations in real-time
    - Maintain version history
    """
    
    # Distinct colors for users
    USER_COLORS = [
        "#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4",
        "#FFEAA7", "#DDA0DD", "#98D8C8", "#F7DC6F",
        "#BB8FCE", "#85C1E9", "#F8B500", "#FF6F61"
    ]
    
    def __init__(self):
        # paper_id -> set of websocket connections
        self.connections: Dict[str, Set[Any]] = defaultdict(set)
        # paper_id -> user_id -> UserPresence
        self.presence: Dict[str, Dict[str, UserPresence]] = defaultdict(dict)
        # paper_id -> user_id -> CursorPosition
        self.cursors: Dict[str, Dict[str, CursorPosition]] = defaultdict(dict)
        # paper_id -> list of CollabAnnotation
        self.annotations: Dict[str, List[CollabAnnotation]] = defaultdict(list)
        # paper_id -> list of VersionEntry
        self.version_history: Dict[str, List[VersionEntry]] = defaultdict(list)
        # user_id -> color assignment
        self.user_colors: Dict[str, str] = {}
        self.color_index = 0
    
    def _assign_color(self, user_id: str) -> str:
        """Assign a consistent color to a user."""
        if user_id not in self.user_colors:
            self.user_colors[user_id] = self.USER_COLORS[self.color_index % len(self.USER_COLORS)]
            self.color_index += 1
        return self.user_colors[user_id]
    
    async def connect(self, websocket: Any, paper_id: str, user_id: str, user_name: str):
        """Handle new WebSocket connection."""
        await websocket.accept()
        self.connections[paper_id].add(websocket)
        
        # Create presence
        color = self._assign_color(user_id)
        now = datetime.now()
        
        presence = UserPresence(
            user_id=user_id,
            user_name=user_name,
            user_color=color,
            joined_at=now,
            last_active=now
        )
        self.presence[paper_id][user_id] = presence
        
        # Broadcast join event
        await self.broadcast(paper_id, CollabEvent(
            event_type=CollabEventType.USER_JOIN,
            paper_id=paper_id,
            user_id=user_id,
            data=presence.to_dict()
        ))
        
        # Send current state to new user
        await self._send_initial_state(websocket, paper_id)
    
    async def disconnect(self, paper_id: str, user_id: str, websocket: Any):
        """Handle WebSocket disconnection."""
        if websocket in self.connections[paper_id]:
            self.connections[paper_id].remove(websocket)
        
        if user_id in self.presence[paper_id]:
            del self.presence[paper_id][user_id]
        
        if user_id in self.cursors[paper_id]:
            del self.cursors[paper_id][user_id]
        
        # Broadcast leave event
        await self.broadcast(paper_id, CollabEvent(
            event_type=CollabEventType.USER_LEAVE,
            paper_id=paper_id,
            user_id=user_id,
            data={"user_id": user_id}
        ))
    
    async def _send_initial_state(self, websocket: Any, paper_id: str):
        """Send current collaboration state to a new user."""
        state = {
            "type": "initial_state",
            "presence": [p.to_dict() for p in self.presence[paper_id].values()],
            "cursors": [c.to_dict() for c in self.cursors[paper_id].values()],
            "annotations": [a.to_dict() for a in self.annotations[paper_id]]
        }
        await websocket.send_json(state)
    
    async def broadcast(self, paper_id: str, event: CollabEvent, exclude_user: str = None):
        """Broadcast an event to all users viewing a paper."""
        message = event.to_dict()
        
        disconnected = set()
        for ws in self.connections[paper_id]:
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.add(ws)
        
        # Clean up disconnected sockets
        for ws in disconnected:
            self.connections[paper_id].discard(ws)
    
    async def update_cursor(
        self,
        paper_id: str,
        user_id: str,
        user_name: str,
        section: str,
        offset: int
    ):
        """Update and broadcast cursor position."""
        color = self._assign_color(user_id)
        
        cursor = CursorPosition(
            user_id=user_id,
            user_name=user_name,
            user_color=color,
            section=section,
            offset=offset
        )
        self.cursors[paper_id][user_id] = cursor
        
        # Update last active time
        if user_id in self.presence[paper_id]:
            self.presence[paper_id][user_id].last_active = datetime.now()
            self.presence[paper_id][user_id].current_section = section
        
        await self.broadcast(paper_id, CollabEvent(
            event_type=CollabEventType.CURSOR_MOVE,
            paper_id=paper_id,
            user_id=user_id,
            data=cursor.to_dict()
        ))
    
    async def add_annotation(
        self,
        paper_id: str,
        user_id: str,
        user_name: str,
        content: str,
        section: str,
        start_offset: int,
        end_offset: int
    ) -> CollabAnnotation:
        """Add a new annotation and broadcast."""
        annotation_id = f"ann_{paper_id}_{len(self.annotations[paper_id])}_{datetime.now().timestamp()}"
        now = datetime.now()
        
        annotation = CollabAnnotation(
            id=annotation_id,
            paper_id=paper_id,
            user_id=user_id,
            user_name=user_name,
            content=content,
            section=section,
            start_offset=start_offset,
            end_offset=end_offset,
            created_at=now,
            updated_at=now
        )
        
        self.annotations[paper_id].append(annotation)
        
        # Add to version history
        self._add_version(paper_id, user_id, user_name, "annotation_add", f"Added annotation in {section}")
        
        await self.broadcast(paper_id, CollabEvent(
            event_type=CollabEventType.ANNOTATION_ADD,
            paper_id=paper_id,
            user_id=user_id,
            data=annotation.to_dict()
        ))
        
        return annotation
    
    async def add_reply(
        self,
        paper_id: str,
        annotation_id: str,
        user_id: str,
        user_name: str,
        content: str
    ) -> Dict:
        """Add a reply to an annotation."""
        reply = {
            "user_id": user_id,
            "user_name": user_name,
            "content": content,
            "timestamp": datetime.now().isoformat()
        }
        
        for ann in self.annotations[paper_id]:
            if ann.id == annotation_id:
                ann.replies.append(reply)
                ann.updated_at = datetime.now()
                
                await self.broadcast(paper_id, CollabEvent(
                    event_type=CollabEventType.COMMENT_ADD,
                    paper_id=paper_id,
                    user_id=user_id,
                    data={"annotation_id": annotation_id, "reply": reply}
                ))
                
                return reply
        
        return {}
    
    async def resolve_annotation(self, paper_id: str, annotation_id: str, user_id: str):
        """Mark an annotation as resolved."""
        for ann in self.annotations[paper_id]:
            if ann.id == annotation_id:
                ann.resolved = True
                ann.updated_at = datetime.now()
                
                await self.broadcast(paper_id, CollabEvent(
                    event_type=CollabEventType.ANNOTATION_UPDATE,
                    paper_id=paper_id,
                    user_id=user_id,
                    data={"annotation_id": annotation_id, "resolved": True}
                ))
                break
    
    def _add_version(self, paper_id: str, user_id: str, user_name: str, change_type: str, summary: str):
        """Add entry to version history."""
        version = len(self.version_history[paper_id]) + 1
        
        entry = VersionEntry(
            version=version,
            user_id=user_id,
            user_name=user_name,
            change_type=change_type,
            change_summary=summary,
            timestamp=datetime.now()
        )
        
        self.version_history[paper_id].append(entry)
    
    def get_presence(self, paper_id: str) -> List[UserPresence]:
        """Get all users currently viewing a paper."""
        return list(self.presence[paper_id].values())
    
    def get_cursors(self, paper_id: str) -> List[CursorPosition]:
        """Get all cursor positions for a paper."""
        return list(self.cursors[paper_id].values())
    
    def get_annotations(self, paper_id: str) -> List[CollabAnnotation]:
        """Get all annotations for a paper."""
        return self.annotations[paper_id]
    
    def get_version_history(self, paper_id: str, limit: int = 50) -> List[VersionEntry]:
        """Get version history for a paper."""
        return self.version_history[paper_id][-limit:]


# Global manager instance
collab_manager = CollaborationWSManager()

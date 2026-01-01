"""
Base memory interface for AI agents.
Defines the contract for different memory implementations.
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from datetime import datetime
from dataclasses import dataclass


@dataclass
class MemoryEntry:
    """Represents a single memory entry."""
    id: str
    user_id: str
    session_id: Optional[str]
    content: Dict[str, Any]
    timestamp: datetime
    memory_type: str  # 'working', 'short_term', 'long_term', 'semantic'
    metadata: Optional[Dict[str, Any]] = None
    ttl: Optional[int] = None  # Time to live in seconds


@dataclass
class ConversationMessage:
    """Represents a single message in a conversation."""
    role: str  # 'user', 'assistant', 'system'
    content: str
    timestamp: datetime
    metadata: Optional[Dict[str, Any]] = None


class MemoryStore(ABC):
    """Abstract base class for memory storage implementations."""

    @abstractmethod
    async def store(self, entry: MemoryEntry) -> bool:
        """
        Store a memory entry.

        Args:
            entry: MemoryEntry to store

        Returns:
            bool: True if stored successfully
        """
        pass

    @abstractmethod
    async def retrieve(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """
        Retrieve memory entries.

        Args:
            user_id: User identifier
            session_id: Optional session identifier
            limit: Maximum number of entries to retrieve
            filters: Optional filters to apply

        Returns:
            List of MemoryEntry objects
        """
        pass

    @abstractmethod
    async def delete(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        entry_id: Optional[str] = None
    ) -> bool:
        """
        Delete memory entries.

        Args:
            user_id: User identifier
            session_id: Optional session identifier
            entry_id: Optional specific entry to delete

        Returns:
            bool: True if deleted successfully
        """
        pass

    @abstractmethod
    async def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """
        Semantic search for relevant memories.

        Args:
            query: Search query
            user_id: User identifier
            top_k: Number of results to return
            filters: Optional filters to apply

        Returns:
            List of relevant MemoryEntry objects
        """
        pass


class MemoryManager(ABC):
    """Abstract memory manager that coordinates different memory stores."""

    @abstractmethod
    async def add_message(
        self,
        user_id: str,
        session_id: str,
        message: ConversationMessage
    ) -> bool:
        """Add a conversation message to memory."""
        pass

    @abstractmethod
    async def get_context(
        self,
        user_id: str,
        session_id: str,
        include_semantic: bool = True
    ) -> Dict[str, Any]:
        """
        Build complete context for the agent.

        Returns a dictionary with:
        - working_memory: Current session context
        - recent_history: Recent conversation messages
        - long_term_facts: Persistent user facts
        - semantic_context: Relevant retrieved information (if include_semantic=True)
        """
        pass

    @abstractmethod
    async def consolidate_memory(
        self,
        user_id: str,
        session_id: str
    ) -> bool:
        """
        Consolidate working memory into long-term storage.
        Called periodically or at session end.
        """
        pass

    @abstractmethod
    async def clear_session(
        self,
        user_id: str,
        session_id: str
    ) -> bool:
        """Clear session-specific memory."""
        pass

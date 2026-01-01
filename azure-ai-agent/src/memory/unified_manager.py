"""
Unified memory manager that coordinates all memory stores.
Implements hierarchical memory access and consolidation.
"""
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
import logging

from .base import MemoryManager, ConversationMessage, MemoryEntry
from .redis_memory import RedisMemoryStore
from .cosmos_memory import CosmosMemoryStore
from .search_memory import AzureSearchMemoryStore

logger = logging.getLogger(__name__)


class UnifiedMemoryManager(MemoryManager):
    """
    Unified memory manager that orchestrates multiple memory stores.

    Memory hierarchy:
    1. Working Memory (Redis) - Current session context
    2. Short-term Memory (Cosmos DB) - Recent conversations
    3. Long-term Memory (Cosmos DB) - User profiles and facts
    4. Semantic Memory (Azure AI Search) - Searchable knowledge base
    """

    def __init__(
        self,
        redis_store: RedisMemoryStore,
        cosmos_store: CosmosMemoryStore,
        search_store: Optional[AzureSearchMemoryStore] = None,
        embedding_function: Optional[callable] = None
    ):
        """
        Initialize unified memory manager.

        Args:
            redis_store: Redis memory store for working memory
            cosmos_store: Cosmos DB store for persistent memory
            search_store: Optional Azure AI Search store for semantic search
            embedding_function: Optional function to generate embeddings
        """
        self.redis = redis_store
        self.cosmos = cosmos_store
        self.search = search_store
        self.embedding_function = embedding_function

    async def initialize(self):
        """Initialize all memory stores."""
        try:
            await self.redis.connect()
            await self.cosmos.initialize()
            if self.search:
                await self.search.initialize()
            logger.info("All memory stores initialized successfully")
        except Exception as e:
            logger.error(f"Error initializing memory stores: {e}")
            raise

    async def cleanup(self):
        """Cleanup and close all connections."""
        await self.redis.disconnect()
        await self.cosmos.disconnect()
        if self.search:
            await self.search.disconnect()

    async def add_message(
        self,
        user_id: str,
        session_id: str,
        message: ConversationMessage
    ) -> bool:
        """Add a conversation message to memory."""
        try:
            # Create memory entry
            entry = MemoryEntry(
                id=f"msg_{uuid.uuid4()}",
                user_id=user_id,
                session_id=session_id,
                content={
                    'role': message.role,
                    'content': message.content,
                    'metadata': message.metadata or {}
                },
                timestamp=message.timestamp,
                memory_type='conversation',
                ttl=3600  # 1 hour in Redis
            )

            # Store in working memory (Redis) immediately
            await self.redis.store(entry)

            # Also store in short-term memory (Cosmos DB) for persistence
            cosmos_entry = MemoryEntry(
                id=entry.id,
                user_id=user_id,
                session_id=session_id,
                content=entry.content,
                timestamp=entry.timestamp,
                memory_type='conversation',
                ttl=86400 * 30  # 30 days TTL in Cosmos DB
            )
            await self.cosmos.store(cosmos_entry)

            # Optionally index in semantic search if it's important
            if self.search and message.role == 'user' and len(message.content) > 20:
                # Generate embedding if function is provided
                embedding = None
                if self.embedding_function:
                    embedding = await self.embedding_function(message.content)

                search_entry = MemoryEntry(
                    id=entry.id,
                    user_id=user_id,
                    session_id=session_id,
                    content={'text': message.content},
                    timestamp=entry.timestamp,
                    memory_type='conversation'
                )
                await self.search.store(search_entry, embedding)

            logger.debug(f"Added message to memory for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Error adding message to memory: {e}")
            return False

    async def get_context(
        self,
        user_id: str,
        session_id: str,
        include_semantic: bool = True,
        semantic_query: Optional[str] = None,
        max_history: int = 10
    ) -> Dict[str, Any]:
        """
        Build complete context for the agent.

        Returns:
            Dictionary with:
            - working_memory: Current session context
            - recent_history: Recent conversation messages
            - long_term_facts: Persistent user facts
            - user_profile: User profile information
            - semantic_context: Relevant retrieved information
        """
        try:
            context = {
                'working_memory': {},
                'recent_history': [],
                'long_term_facts': [],
                'user_profile': {},
                'semantic_context': []
            }

            # 1. Get working memory from Redis
            context['working_memory'] = await self.redis.get_session_context(user_id, session_id)

            # 2. Get recent conversation history from Redis (fast) or Cosmos DB
            recent_entries = await self.redis.retrieve(user_id, session_id, limit=max_history)

            if not recent_entries:
                # Fallback to Cosmos DB if not in Redis
                recent_entries = await self.cosmos.retrieve(
                    user_id,
                    session_id,
                    limit=max_history,
                    filters={'memory_type': 'conversation'}
                )

            # Convert to messages
            context['recent_history'] = [
                {
                    'role': entry.content.get('role', 'unknown'),
                    'content': entry.content.get('content', ''),
                    'timestamp': entry.timestamp.isoformat(),
                    'metadata': entry.content.get('metadata', {})
                }
                for entry in recent_entries
            ]

            # 3. Get long-term facts from Cosmos DB
            facts = await self.cosmos.get_learned_facts(user_id, min_confidence=0.5)
            context['long_term_facts'] = facts

            # 4. Get user profile
            profile = await self.cosmos.get_user_profile(user_id)
            context['user_profile'] = profile or {}

            # 5. Get semantic context if requested
            if include_semantic and self.search and semantic_query:
                # Generate embedding for query
                query_embedding = None
                if self.embedding_function:
                    query_embedding = await self.embedding_function(semantic_query)

                # Semantic search
                semantic_entries = await self.search.search(
                    query=semantic_query,
                    user_id=user_id,
                    top_k=5,
                    query_embedding=query_embedding,
                    use_hybrid=True
                )

                context['semantic_context'] = [
                    {
                        'content': entry.content.get('text', ''),
                        'timestamp': entry.timestamp.isoformat(),
                        'score': entry.metadata.get('search_score', 0.0) if entry.metadata else 0.0
                    }
                    for entry in semantic_entries
                ]

            logger.debug(f"Built context for session {session_id}")
            return context

        except Exception as e:
            logger.error(f"Error building context: {e}")
            return {
                'working_memory': {},
                'recent_history': [],
                'long_term_facts': [],
                'user_profile': {},
                'semantic_context': []
            }

    async def consolidate_memory(
        self,
        user_id: str,
        session_id: str
    ) -> bool:
        """
        Consolidate working memory into long-term storage.
        This should be called periodically or at session end.
        """
        try:
            # Get all messages from this session
            messages = await self.cosmos.retrieve(
                user_id,
                session_id,
                limit=1000,
                filters={'memory_type': 'conversation'}
            )

            if not messages:
                return True

            # TODO: Use LLM to extract key facts and insights
            # For now, we'll do simple consolidation

            # Update interaction count in user profile
            profile = await self.cosmos.get_user_profile(user_id) or {}

            if 'interaction_count' not in profile:
                profile['interaction_count'] = 0
            profile['interaction_count'] += len(messages)

            profile['last_seen'] = datetime.utcnow().isoformat()

            if 'first_seen' not in profile:
                profile['first_seen'] = messages[-1].timestamp.isoformat()

            await self.cosmos.update_user_profile(user_id, profile)

            logger.info(f"Consolidated memory for session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Error consolidating memory: {e}")
            return False

    async def clear_session(
        self,
        user_id: str,
        session_id: str
    ) -> bool:
        """Clear session-specific memory (working memory only)."""
        try:
            # Clear from Redis
            await self.redis.delete(user_id, session_id)

            # Note: We don't delete from Cosmos DB - that's long-term storage
            # Only clear working memory

            logger.info(f"Cleared session {session_id}")
            return True

        except Exception as e:
            logger.error(f"Error clearing session: {e}")
            return False

    async def delete_user_data(
        self,
        user_id: str
    ) -> bool:
        """
        Delete all user data (GDPR compliance).
        USE WITH CAUTION - this is irreversible.
        """
        try:
            # Delete from all stores
            await self.redis.delete(user_id)
            await self.cosmos.delete(user_id)
            if self.search:
                await self.search.delete(user_id)

            logger.warning(f"Deleted all data for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error deleting user data: {e}")
            return False

    async def update_session_context(
        self,
        user_id: str,
        session_id: str,
        context_updates: Dict[str, Any]
    ) -> bool:
        """Update working memory context with new information."""
        try:
            # Get current context
            current = await self.redis.get_session_context(user_id, session_id)

            # Merge updates
            current.update(context_updates)

            # Save back
            await self.redis.update_session_context(user_id, session_id, current)

            return True

        except Exception as e:
            logger.error(f"Error updating session context: {e}")
            return False

    async def add_knowledge(
        self,
        user_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None
    ) -> bool:
        """
        Add knowledge to semantic memory.
        Useful for adding external documents or important information.
        """
        if not self.search:
            logger.warning("Search store not configured")
            return False

        try:
            entry = MemoryEntry(
                id=f"knowledge_{uuid.uuid4()}",
                user_id=user_id,
                session_id=session_id,
                content={'text': content},
                timestamp=datetime.utcnow(),
                memory_type='knowledge',
                metadata=metadata
            )

            # Generate embedding
            embedding = None
            if self.embedding_function:
                embedding = await self.embedding_function(content)

            # Store in search index
            await self.search.store(entry, embedding)

            # Also store in Cosmos DB for backup
            await self.cosmos.store(entry)

            logger.info(f"Added knowledge to semantic memory")
            return True

        except Exception as e:
            logger.error(f"Error adding knowledge: {e}")
            return False

    async def search_knowledge(
        self,
        user_id: str,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """Search knowledge base semantically."""
        if not self.search:
            logger.warning("Search store not configured")
            return []

        try:
            # Generate query embedding
            query_embedding = None
            if self.embedding_function:
                query_embedding = await self.embedding_function(query)

            # Search
            results = await self.search.search(
                query=query,
                user_id=user_id,
                top_k=top_k,
                query_embedding=query_embedding,
                filters={'memory_type': 'knowledge'}
            )

            return [
                {
                    'content': entry.content.get('text', ''),
                    'timestamp': entry.timestamp.isoformat(),
                    'score': entry.metadata.get('search_score', 0.0) if entry.metadata else 0.0,
                    'metadata': entry.metadata
                }
                for entry in results
            ]

        except Exception as e:
            logger.error(f"Error searching knowledge: {e}")
            return []

"""
Redis-based working memory implementation.
Provides fast, in-memory storage for current session context.
"""
import json
import redis.asyncio as redis
from typing import Any, Dict, List, Optional
from datetime import datetime
import logging

from .base import MemoryStore, MemoryEntry

logger = logging.getLogger(__name__)


class RedisMemoryStore(MemoryStore):
    """Redis-based implementation for working memory."""

    def __init__(
        self,
        host: str,
        port: int = 6380,
        password: Optional[str] = None,
        ssl: bool = True,
        db: int = 0,
        default_ttl: int = 3600  # 1 hour default
    ):
        """
        Initialize Redis memory store.

        Args:
            host: Redis host (Azure Cache for Redis endpoint)
            port: Redis port (6380 for SSL)
            password: Redis password (Azure access key)
            ssl: Whether to use SSL
            db: Redis database number
            default_ttl: Default TTL in seconds
        """
        self.host = host
        self.port = port
        self.password = password
        self.ssl = ssl
        self.db = db
        self.default_ttl = default_ttl
        self._client: Optional[redis.Redis] = None

    async def connect(self):
        """Establish connection to Redis."""
        if self._client is None:
            self._client = redis.Redis(
                host=self.host,
                port=self.port,
                password=self.password,
                ssl=self.ssl,
                db=self.db,
                decode_responses=True
            )
            logger.info(f"Connected to Redis at {self.host}:{self.port}")

    async def disconnect(self):
        """Close Redis connection."""
        if self._client:
            await self._client.close()
            self._client = None

    def _build_key(self, user_id: str, session_id: Optional[str], entry_id: Optional[str] = None) -> str:
        """Build Redis key for storage."""
        if entry_id:
            return f"memory:{user_id}:{session_id}:{entry_id}"
        elif session_id:
            return f"session:{user_id}:{session_id}"
        else:
            return f"user:{user_id}"

    async def store(self, entry: MemoryEntry) -> bool:
        """Store a memory entry in Redis."""
        await self.connect()

        try:
            key = self._build_key(entry.user_id, entry.session_id, entry.id)

            # Serialize entry
            data = {
                'id': entry.id,
                'user_id': entry.user_id,
                'session_id': entry.session_id,
                'content': entry.content,
                'timestamp': entry.timestamp.isoformat(),
                'memory_type': entry.memory_type,
                'metadata': entry.metadata or {}
            }

            # Store with TTL
            ttl = entry.ttl or self.default_ttl
            await self._client.setex(
                key,
                ttl,
                json.dumps(data)
            )

            # Also add to session set for easy retrieval
            if entry.session_id:
                session_key = f"session:{entry.user_id}:{entry.session_id}:messages"
                await self._client.zadd(
                    session_key,
                    {entry.id: entry.timestamp.timestamp()}
                )
                await self._client.expire(session_key, ttl)

            logger.debug(f"Stored entry {entry.id} in Redis with TTL {ttl}s")
            return True

        except Exception as e:
            logger.error(f"Error storing entry in Redis: {e}")
            return False

    async def retrieve(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """Retrieve memory entries from Redis."""
        await self.connect()

        try:
            if not session_id:
                return []

            # Get message IDs from sorted set (most recent first)
            session_key = f"session:{user_id}:{session_id}:messages"
            message_ids = await self._client.zrevrange(session_key, 0, limit - 1)

            if not message_ids:
                return []

            # Retrieve each message
            entries = []
            for msg_id in message_ids:
                key = self._build_key(user_id, session_id, msg_id)
                data = await self._client.get(key)

                if data:
                    entry_dict = json.loads(data)
                    entry = MemoryEntry(
                        id=entry_dict['id'],
                        user_id=entry_dict['user_id'],
                        session_id=entry_dict.get('session_id'),
                        content=entry_dict['content'],
                        timestamp=datetime.fromisoformat(entry_dict['timestamp']),
                        memory_type=entry_dict['memory_type'],
                        metadata=entry_dict.get('metadata')
                    )
                    entries.append(entry)

            logger.debug(f"Retrieved {len(entries)} entries from Redis")
            return entries

        except Exception as e:
            logger.error(f"Error retrieving entries from Redis: {e}")
            return []

    async def delete(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        entry_id: Optional[str] = None
    ) -> bool:
        """Delete memory entries from Redis."""
        await self.connect()

        try:
            if entry_id:
                # Delete specific entry
                key = self._build_key(user_id, session_id, entry_id)
                await self._client.delete(key)

                # Remove from session set
                if session_id:
                    session_key = f"session:{user_id}:{session_id}:messages"
                    await self._client.zrem(session_key, entry_id)

            elif session_id:
                # Delete entire session
                pattern = f"memory:{user_id}:{session_id}:*"
                keys = await self._client.keys(pattern)
                if keys:
                    await self._client.delete(*keys)

                session_key = f"session:{user_id}:{session_id}:messages"
                await self._client.delete(session_key)

            else:
                # Delete all user data
                pattern = f"*:{user_id}:*"
                keys = await self._client.keys(pattern)
                if keys:
                    await self._client.delete(*keys)

            logger.debug(f"Deleted entries from Redis for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error deleting entries from Redis: {e}")
            return False

    async def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """
        Redis doesn't support semantic search natively.
        This method returns empty list - use Azure AI Search for semantic search.
        """
        logger.warning("Redis doesn't support semantic search. Use Azure AI Search instead.")
        return []

    async def get_session_context(self, user_id: str, session_id: str) -> Dict[str, Any]:
        """Get current session context as a dictionary."""
        await self.connect()

        context_key = f"session:{user_id}:{session_id}:context"
        data = await self._client.get(context_key)

        if data:
            return json.loads(data)
        return {}

    async def update_session_context(
        self,
        user_id: str,
        session_id: str,
        context: Dict[str, Any],
        ttl: Optional[int] = None
    ) -> bool:
        """Update session context."""
        await self.connect()

        try:
            context_key = f"session:{user_id}:{session_id}:context"
            ttl = ttl or self.default_ttl

            await self._client.setex(
                context_key,
                ttl,
                json.dumps(context)
            )
            return True

        except Exception as e:
            logger.error(f"Error updating session context: {e}")
            return False

    async def increment_counter(
        self,
        key: str,
        amount: int = 1,
        ttl: Optional[int] = None
    ) -> int:
        """Increment a counter (useful for rate limiting)."""
        await self.connect()

        value = await self._client.incr(key, amount)

        if ttl:
            await self._client.expire(key, ttl)

        return value

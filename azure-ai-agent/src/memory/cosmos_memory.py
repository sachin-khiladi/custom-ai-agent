"""
Azure Cosmos DB-based memory implementation.
Provides durable storage for short-term and long-term memory.
"""
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
import logging
from azure.cosmos.aio import CosmosClient
from azure.cosmos import PartitionKey, exceptions

from .base import MemoryStore, MemoryEntry

logger = logging.getLogger(__name__)


class CosmosMemoryStore(MemoryStore):
    """Cosmos DB implementation for persistent memory storage."""

    def __init__(
        self,
        endpoint: str,
        key: str,
        database_name: str = "agent_memory",
        container_name: str = "memories",
        partition_key: str = "/user_id"
    ):
        """
        Initialize Cosmos DB memory store.

        Args:
            endpoint: Cosmos DB endpoint URL
            key: Cosmos DB access key
            database_name: Database name
            container_name: Container name
            partition_key: Partition key path
        """
        self.endpoint = endpoint
        self.key = key
        self.database_name = database_name
        self.container_name = container_name
        self.partition_key = partition_key
        self._client: Optional[CosmosClient] = None
        self._database = None
        self._container = None

    async def connect(self):
        """Establish connection to Cosmos DB."""
        if self._client is None:
            self._client = CosmosClient(self.endpoint, self.key)
            self._database = self._client.get_database_client(self.database_name)
            self._container = self._database.get_container_client(self.container_name)
            logger.info(f"Connected to Cosmos DB: {self.database_name}/{self.container_name}")

    async def initialize(self):
        """Initialize database and container if they don't exist."""
        if self._client is None:
            self._client = CosmosClient(self.endpoint, self.key)

        # Create database
        try:
            self._database = await self._client.create_database_if_not_exists(self.database_name)
            logger.info(f"Database '{self.database_name}' ready")
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error creating database: {e}")
            raise

        # Create container with partition key
        try:
            self._container = await self._database.create_container_if_not_exists(
                id=self.container_name,
                partition_key=PartitionKey(path=self.partition_key),
                offer_throughput=400  # Start with 400 RU/s
            )
            logger.info(f"Container '{self.container_name}' ready")
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error creating container: {e}")
            raise

    async def disconnect(self):
        """Close Cosmos DB connection."""
        if self._client:
            await self._client.close()
            self._client = None
            self._database = None
            self._container = None

    def _entry_to_document(self, entry: MemoryEntry) -> Dict[str, Any]:
        """Convert MemoryEntry to Cosmos DB document."""
        doc = {
            'id': entry.id,
            'user_id': entry.user_id,
            'session_id': entry.session_id,
            'content': entry.content,
            'timestamp': entry.timestamp.isoformat(),
            'memory_type': entry.memory_type,
            'metadata': entry.metadata or {},
            '_ts': int(entry.timestamp.timestamp())
        }

        # Add TTL if specified
        if entry.ttl:
            doc['ttl'] = entry.ttl

        return doc

    def _document_to_entry(self, doc: Dict[str, Any]) -> MemoryEntry:
        """Convert Cosmos DB document to MemoryEntry."""
        return MemoryEntry(
            id=doc['id'],
            user_id=doc['user_id'],
            session_id=doc.get('session_id'),
            content=doc['content'],
            timestamp=datetime.fromisoformat(doc['timestamp']),
            memory_type=doc['memory_type'],
            metadata=doc.get('metadata'),
            ttl=doc.get('ttl')
        )

    async def store(self, entry: MemoryEntry) -> bool:
        """Store a memory entry in Cosmos DB."""
        await self.connect()

        try:
            doc = self._entry_to_document(entry)
            await self._container.upsert_item(doc)
            logger.debug(f"Stored entry {entry.id} in Cosmos DB")
            return True

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error storing entry in Cosmos DB: {e}")
            return False

    async def retrieve(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """Retrieve memory entries from Cosmos DB."""
        await self.connect()

        try:
            # Build query
            query = "SELECT * FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]

            if session_id:
                query += " AND c.session_id = @session_id"
                parameters.append({"name": "@session_id", "value": session_id})

            if filters:
                for key, value in filters.items():
                    query += f" AND c.{key} = @{key}"
                    parameters.append({"name": f"@{key}", "value": value})

            query += " ORDER BY c.timestamp DESC"
            query += f" OFFSET 0 LIMIT {limit}"

            # Execute query
            items = self._container.query_items(
                query=query,
                parameters=parameters,
                partition_key=user_id
            )

            # Convert to MemoryEntry objects
            entries = []
            async for item in items:
                entries.append(self._document_to_entry(item))

            logger.debug(f"Retrieved {len(entries)} entries from Cosmos DB")
            return entries

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error retrieving entries from Cosmos DB: {e}")
            return []

    async def delete(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        entry_id: Optional[str] = None
    ) -> bool:
        """Delete memory entries from Cosmos DB."""
        await self.connect()

        try:
            if entry_id:
                # Delete specific entry
                await self._container.delete_item(
                    item=entry_id,
                    partition_key=user_id
                )
                logger.debug(f"Deleted entry {entry_id}")

            elif session_id:
                # Delete all entries for a session
                query = "SELECT c.id FROM c WHERE c.user_id = @user_id AND c.session_id = @session_id"
                parameters = [
                    {"name": "@user_id", "value": user_id},
                    {"name": "@session_id", "value": session_id}
                ]

                items = self._container.query_items(
                    query=query,
                    parameters=parameters,
                    partition_key=user_id
                )

                async for item in items:
                    await self._container.delete_item(
                        item=item['id'],
                        partition_key=user_id
                    )

            else:
                # Delete all entries for a user
                query = "SELECT c.id FROM c WHERE c.user_id = @user_id"
                parameters = [{"name": "@user_id", "value": user_id}]

                items = self._container.query_items(
                    query=query,
                    parameters=parameters,
                    partition_key=user_id
                )

                async for item in items:
                    await self._container.delete_item(
                        item=item['id'],
                        partition_key=user_id
                    )

            logger.debug(f"Deleted entries from Cosmos DB for user {user_id}")
            return True

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error deleting entries from Cosmos DB: {e}")
            return False

    async def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """
        Basic text search in Cosmos DB.
        For semantic search, use Azure AI Search instead.
        """
        await self.connect()

        try:
            # Basic CONTAINS search
            sql_query = """
                SELECT * FROM c
                WHERE c.user_id = @user_id
                AND CONTAINS(LOWER(ToString(c.content)), LOWER(@query))
                ORDER BY c.timestamp DESC
                OFFSET 0 LIMIT @limit
            """

            parameters = [
                {"name": "@user_id", "value": user_id},
                {"name": "@query", "value": query},
                {"name": "@limit", "value": top_k}
            ]

            items = self._container.query_items(
                query=sql_query,
                parameters=parameters,
                partition_key=user_id
            )

            entries = []
            async for item in items:
                entries.append(self._document_to_entry(item))

            logger.debug(f"Found {len(entries)} entries matching query")
            return entries

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error searching in Cosmos DB: {e}")
            return []

    async def get_user_profile(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Get user profile from long-term memory."""
        await self.connect()

        try:
            query = """
                SELECT * FROM c
                WHERE c.user_id = @user_id
                AND c.memory_type = 'user_profile'
            """
            parameters = [{"name": "@user_id", "value": user_id}]

            items = self._container.query_items(
                query=query,
                parameters=parameters,
                partition_key=user_id
            )

            async for item in items:
                return item.get('content', {})

            return None

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error retrieving user profile: {e}")
            return None

    async def update_user_profile(
        self,
        user_id: str,
        profile_data: Dict[str, Any]
    ) -> bool:
        """Update or create user profile."""
        await self.connect()

        try:
            doc = {
                'id': f"profile_{user_id}",
                'user_id': user_id,
                'session_id': None,
                'content': profile_data,
                'timestamp': datetime.utcnow().isoformat(),
                'memory_type': 'user_profile',
                'metadata': {}
            }

            await self._container.upsert_item(doc)
            logger.debug(f"Updated profile for user {user_id}")
            return True

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error updating user profile: {e}")
            return False

    async def add_learned_fact(
        self,
        user_id: str,
        fact: str,
        confidence: float = 1.0,
        source_session: Optional[str] = None
    ) -> bool:
        """Add a learned fact to long-term memory."""
        await self.connect()

        try:
            fact_entry = MemoryEntry(
                id=f"fact_{uuid.uuid4()}",
                user_id=user_id,
                session_id=source_session,
                content={
                    'fact': fact,
                    'confidence': confidence,
                    'learned_at': datetime.utcnow().isoformat()
                },
                timestamp=datetime.utcnow(),
                memory_type='learned_fact',
                metadata={'source_session': source_session}
            )

            await self.store(fact_entry)
            logger.debug(f"Added learned fact for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error adding learned fact: {e}")
            return False

    async def get_learned_facts(
        self,
        user_id: str,
        min_confidence: float = 0.5
    ) -> List[Dict[str, Any]]:
        """Retrieve learned facts for a user."""
        await self.connect()

        try:
            query = """
                SELECT * FROM c
                WHERE c.user_id = @user_id
                AND c.memory_type = 'learned_fact'
                AND c.content.confidence >= @min_confidence
                ORDER BY c.timestamp DESC
            """
            parameters = [
                {"name": "@user_id", "value": user_id},
                {"name": "@min_confidence", "value": min_confidence}
            ]

            items = self._container.query_items(
                query=query,
                parameters=parameters,
                partition_key=user_id
            )

            facts = []
            async for item in items:
                facts.append(item['content'])

            return facts

        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Error retrieving learned facts: {e}")
            return []

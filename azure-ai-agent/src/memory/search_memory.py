"""
Azure AI Search-based semantic memory implementation.
Provides vector search capabilities for semantic retrieval.
"""
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
import logging
from azure.search.documents.aio import SearchClient
from azure.search.documents.indexes.aio import SearchIndexClient
from azure.search.documents.indexes.models import (
    SearchIndex,
    SimpleField,
    SearchableField,
    SearchField,
    SearchFieldDataType,
    VectorSearch,
    HnswAlgorithmConfiguration,
    VectorSearchProfile,
)
from azure.core.credentials import AzureKeyCredential

from .base import MemoryStore, MemoryEntry

logger = logging.getLogger(__name__)


class AzureSearchMemoryStore(MemoryStore):
    """Azure AI Search implementation for semantic memory."""

    def __init__(
        self,
        endpoint: str,
        key: str,
        index_name: str = "agent-semantic-memory",
        embedding_dimensions: int = 1536  # text-embedding-ada-002
    ):
        """
        Initialize Azure AI Search memory store.

        Args:
            endpoint: Azure AI Search endpoint
            key: Azure AI Search admin key
            index_name: Name of the search index
            embedding_dimensions: Dimension of embedding vectors
        """
        self.endpoint = endpoint
        self.key = key
        self.index_name = index_name
        self.embedding_dimensions = embedding_dimensions
        self.credential = AzureKeyCredential(key)
        self._search_client: Optional[SearchClient] = None
        self._index_client: Optional[SearchIndexClient] = None

    async def connect(self):
        """Establish connection to Azure AI Search."""
        if self._search_client is None:
            self._search_client = SearchClient(
                endpoint=self.endpoint,
                index_name=self.index_name,
                credential=self.credential
            )
            self._index_client = SearchIndexClient(
                endpoint=self.endpoint,
                credential=self.credential
            )
            logger.info(f"Connected to Azure AI Search: {self.index_name}")

    async def initialize(self):
        """Initialize search index if it doesn't exist."""
        if self._index_client is None:
            self._index_client = SearchIndexClient(
                endpoint=self.endpoint,
                credential=self.credential
            )

        # Define index schema
        fields = [
            SimpleField(name="id", type=SearchFieldDataType.String, key=True),
            SearchableField(name="user_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="session_id", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="content", type=SearchFieldDataType.String, analyzer_name="standard.lucene"),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                vector_search_dimensions=self.embedding_dimensions,
                vector_search_profile_name="vector-profile"
            ),
            SimpleField(name="timestamp", type=SearchFieldDataType.DateTimeOffset, sortable=True, filterable=True),
            SimpleField(name="memory_type", type=SearchFieldDataType.String, filterable=True),
            SearchableField(name="metadata", type=SearchFieldDataType.String),
        ]

        # Configure vector search
        vector_search = VectorSearch(
            algorithms=[
                HnswAlgorithmConfiguration(name="hnsw-algorithm")
            ],
            profiles=[
                VectorSearchProfile(
                    name="vector-profile",
                    algorithm_configuration_name="hnsw-algorithm"
                )
            ]
        )

        # Create index
        index = SearchIndex(
            name=self.index_name,
            fields=fields,
            vector_search=vector_search
        )

        try:
            await self._index_client.create_or_update_index(index)
            logger.info(f"Search index '{self.index_name}' ready")
        except Exception as e:
            logger.error(f"Error creating search index: {e}")
            raise

    async def disconnect(self):
        """Close connections."""
        if self._search_client:
            await self._search_client.close()
            self._search_client = None
        if self._index_client:
            await self._index_client.close()
            self._index_client = None

    def _entry_to_document(self, entry: MemoryEntry, embedding: Optional[List[float]] = None) -> Dict[str, Any]:
        """Convert MemoryEntry to search document."""
        # Extract text content for search
        content_text = ""
        if isinstance(entry.content, dict):
            if 'text' in entry.content:
                content_text = entry.content['text']
            elif 'content' in entry.content:
                content_text = entry.content['content']
            else:
                content_text = str(entry.content)
        else:
            content_text = str(entry.content)

        doc = {
            'id': entry.id,
            'user_id': entry.user_id,
            'session_id': entry.session_id or "",
            'content': content_text,
            'timestamp': entry.timestamp.isoformat(),
            'memory_type': entry.memory_type,
            'metadata': str(entry.metadata or {})
        }

        if embedding:
            doc['content_vector'] = embedding

        return doc

    def _document_to_entry(self, doc: Dict[str, Any]) -> MemoryEntry:
        """Convert search document to MemoryEntry."""
        return MemoryEntry(
            id=doc['id'],
            user_id=doc['user_id'],
            session_id=doc.get('session_id') if doc.get('session_id') else None,
            content={'text': doc['content']},
            timestamp=datetime.fromisoformat(doc['timestamp'].replace('Z', '+00:00')),
            memory_type=doc['memory_type'],
            metadata=eval(doc.get('metadata', '{}'))  # Note: In production, use json.loads
        )

    async def store(self, entry: MemoryEntry, embedding: Optional[List[float]] = None) -> bool:
        """
        Store a memory entry in Azure AI Search.

        Args:
            entry: MemoryEntry to store
            embedding: Optional pre-computed embedding vector

        Note: You should compute embeddings using Azure OpenAI before calling this
        """
        await self.connect()

        try:
            doc = self._entry_to_document(entry, embedding)
            await self._search_client.upload_documents(documents=[doc])
            logger.debug(f"Stored entry {entry.id} in Azure AI Search")
            return True

        except Exception as e:
            logger.error(f"Error storing entry in Azure AI Search: {e}")
            return False

    async def retrieve(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[MemoryEntry]:
        """Retrieve memory entries using filters."""
        await self.connect()

        try:
            # Build filter expression
            filter_expr = f"user_id eq '{user_id}'"
            if session_id:
                filter_expr += f" and session_id eq '{session_id}'"
            if filters:
                for key, value in filters.items():
                    filter_expr += f" and {key} eq '{value}'"

            # Search
            results = await self._search_client.search(
                search_text="*",
                filter=filter_expr,
                top=limit,
                order_by=["timestamp desc"]
            )

            entries = []
            async for result in results:
                entries.append(self._document_to_entry(result))

            logger.debug(f"Retrieved {len(entries)} entries from Azure AI Search")
            return entries

        except Exception as e:
            logger.error(f"Error retrieving entries from Azure AI Search: {e}")
            return []

    async def delete(
        self,
        user_id: str,
        session_id: Optional[str] = None,
        entry_id: Optional[str] = None
    ) -> bool:
        """Delete memory entries from Azure AI Search."""
        await self.connect()

        try:
            if entry_id:
                # Delete specific entry
                await self._search_client.delete_documents(documents=[{"id": entry_id}])

            else:
                # Find and delete matching entries
                filter_expr = f"user_id eq '{user_id}'"
                if session_id:
                    filter_expr += f" and session_id eq '{session_id}'"

                results = await self._search_client.search(
                    search_text="*",
                    filter=filter_expr,
                    select=["id"]
                )

                docs_to_delete = []
                async for result in results:
                    docs_to_delete.append({"id": result['id']})

                if docs_to_delete:
                    await self._search_client.delete_documents(documents=docs_to_delete)

            logger.debug(f"Deleted entries from Azure AI Search for user {user_id}")
            return True

        except Exception as e:
            logger.error(f"Error deleting entries from Azure AI Search: {e}")
            return False

    async def search(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        query_embedding: Optional[List[float]] = None,
        use_hybrid: bool = True
    ) -> List[MemoryEntry]:
        """
        Semantic search for relevant memories.

        Args:
            query: Search query text
            user_id: User identifier
            top_k: Number of results to return
            filters: Optional filters
            query_embedding: Pre-computed query embedding for vector search
            use_hybrid: Use hybrid search (keyword + vector)
        """
        await self.connect()

        try:
            # Build filter
            filter_expr = f"user_id eq '{user_id}'"
            if filters:
                for key, value in filters.items():
                    filter_expr += f" and {key} eq '{value}'"

            # Perform search
            if query_embedding and use_hybrid:
                # Hybrid search (keyword + vector)
                from azure.search.documents.models import VectorizedQuery

                vector_query = VectorizedQuery(
                    vector=query_embedding,
                    k_nearest_neighbors=top_k,
                    fields="content_vector"
                )

                results = await self._search_client.search(
                    search_text=query,
                    vector_queries=[vector_query],
                    filter=filter_expr,
                    top=top_k
                )

            elif query_embedding:
                # Pure vector search
                from azure.search.documents.models import VectorizedQuery

                vector_query = VectorizedQuery(
                    vector=query_embedding,
                    k_nearest_neighbors=top_k,
                    fields="content_vector"
                )

                results = await self._search_client.search(
                    search_text=None,
                    vector_queries=[vector_query],
                    filter=filter_expr,
                    top=top_k
                )

            else:
                # Keyword search only
                results = await self._search_client.search(
                    search_text=query,
                    filter=filter_expr,
                    top=top_k
                )

            entries = []
            async for result in results:
                entry = self._document_to_entry(result)
                # Add search score to metadata
                if entry.metadata is None:
                    entry.metadata = {}
                entry.metadata['search_score'] = result.get('@search.score', 0.0)
                entries.append(entry)

            logger.debug(f"Found {len(entries)} entries matching query")
            return entries

        except Exception as e:
            logger.error(f"Error searching in Azure AI Search: {e}")
            return []

    async def semantic_search_with_reranking(
        self,
        query: str,
        user_id: str,
        top_k: int = 5,
        query_embedding: Optional[List[float]] = None
    ) -> List[MemoryEntry]:
        """
        Semantic search with AI-powered reranking.
        Requires semantic search to be configured on the index.
        """
        await self.connect()

        try:
            filter_expr = f"user_id eq '{user_id}'"

            results = await self._search_client.search(
                search_text=query,
                filter=filter_expr,
                top=top_k,
                query_type="semantic",
                semantic_configuration_name="default",  # Configure this in Azure Portal
                query_caption="extractive",
                query_answer="extractive"
            )

            entries = []
            async for result in results:
                entry = self._document_to_entry(result)
                if entry.metadata is None:
                    entry.metadata = {}
                entry.metadata['search_score'] = result.get('@search.score', 0.0)
                entry.metadata['reranker_score'] = result.get('@search.reranker_score', 0.0)

                # Add captions if available
                if '@search.captions' in result:
                    entry.metadata['captions'] = result['@search.captions']

                entries.append(entry)

            return entries

        except Exception as e:
            logger.error(f"Error in semantic search: {e}")
            return []

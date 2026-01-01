"""
AI Agent implementation with memory capabilities.
"""
import uuid
from typing import Any, Dict, List, Optional
from datetime import datetime
import logging

from ..memory.base import ConversationMessage
from ..memory.unified_manager import UnifiedMemoryManager
from ..services.azure_openai import AzureOpenAIService

logger = logging.getLogger(__name__)


class AIAgent:
    """
    AI Agent with memory management capabilities.

    Features:
    - Multi-turn conversations with context
    - Hierarchical memory (working, short-term, long-term, semantic)
    - Function calling support
    - Automatic memory consolidation
    """

    def __init__(
        self,
        memory_manager: UnifiedMemoryManager,
        llm_service: AzureOpenAIService,
        system_prompt: Optional[str] = None,
        max_context_messages: int = 10,
        enable_semantic_retrieval: bool = True
    ):
        """
        Initialize AI agent.

        Args:
            memory_manager: Unified memory manager
            llm_service: Azure OpenAI service
            system_prompt: Optional system prompt
            max_context_messages: Maximum messages to include in context
            enable_semantic_retrieval: Whether to use semantic retrieval
        """
        self.memory = memory_manager
        self.llm = llm_service
        self.system_prompt = system_prompt or self._default_system_prompt()
        self.max_context_messages = max_context_messages
        self.enable_semantic_retrieval = enable_semantic_retrieval

    def _default_system_prompt(self) -> str:
        """Get default system prompt."""
        return """You are a helpful AI assistant with access to memory.

You can remember:
- Previous conversations
- User preferences and facts
- Important information from past interactions

Always be helpful, accurate, and remember context from previous conversations."""

    async def initialize(self):
        """Initialize the agent and its dependencies."""
        await self.memory.initialize()
        logger.info("AI Agent initialized")

    async def cleanup(self):
        """Cleanup resources."""
        await self.memory.cleanup()

    async def chat(
        self,
        user_id: str,
        session_id: str,
        user_message: str,
        stream: bool = False,
        functions: Optional[List[Dict[str, Any]]] = None
    ) -> str:
        """
        Process a chat message.

        Args:
            user_id: User identifier
            session_id: Session identifier
            user_message: User's message
            stream: Whether to stream the response
            functions: Optional function definitions

        Returns:
            Assistant's response
        """
        try:
            # Store user message
            user_msg = ConversationMessage(
                role="user",
                content=user_message,
                timestamp=datetime.utcnow()
            )
            await self.memory.add_message(user_id, session_id, user_msg)

            # Build context
            context = await self._build_context(user_id, session_id, user_message)

            # Generate messages for LLM
            messages = self._build_messages(context)

            # Get response from LLM
            if stream:
                # Streaming not implemented in this method
                # Use chat_stream instead
                raise NotImplementedError("Use chat_stream for streaming responses")

            response = await self.llm.chat_completion(
                messages=messages,
                functions=functions,
                temperature=0.7
            )

            assistant_message = response.choices[0].message.content

            # Store assistant message
            assistant_msg = ConversationMessage(
                role="assistant",
                content=assistant_message,
                timestamp=datetime.utcnow(),
                metadata={
                    'model': self.llm.deployment_name,
                    'tokens': response.usage.total_tokens
                }
            )
            await self.memory.add_message(user_id, session_id, assistant_msg)

            # Update session context with relevant info
            await self.memory.update_session_context(
                user_id,
                session_id,
                {
                    'last_interaction': datetime.utcnow().isoformat(),
                    'message_count': context.get('message_count', 0) + 2,
                    'total_tokens': context.get('total_tokens', 0) + response.usage.total_tokens
                }
            )

            return assistant_message

        except Exception as e:
            logger.error(f"Error in chat: {e}")
            raise

    async def chat_stream(
        self,
        user_id: str,
        session_id: str,
        user_message: str
    ):
        """
        Stream chat responses.

        Args:
            user_id: User identifier
            session_id: Session identifier
            user_message: User's message

        Yields:
            Response chunks
        """
        try:
            # Store user message
            user_msg = ConversationMessage(
                role="user",
                content=user_message,
                timestamp=datetime.utcnow()
            )
            await self.memory.add_message(user_id, session_id, user_msg)

            # Build context
            context = await self._build_context(user_id, session_id, user_message)

            # Generate messages for LLM
            messages = self._build_messages(context)

            # Stream response
            full_response = ""
            async for chunk in self.llm.chat_completion_stream(messages=messages):
                full_response += chunk
                yield chunk

            # Store assistant message
            assistant_msg = ConversationMessage(
                role="assistant",
                content=full_response,
                timestamp=datetime.utcnow(),
                metadata={'model': self.llm.deployment_name}
            )
            await self.memory.add_message(user_id, session_id, assistant_msg)

        except Exception as e:
            logger.error(f"Error in chat stream: {e}")
            raise

    async def _build_context(
        self,
        user_id: str,
        session_id: str,
        current_query: str
    ) -> Dict[str, Any]:
        """Build context for the agent."""
        context = await self.memory.get_context(
            user_id=user_id,
            session_id=session_id,
            include_semantic=self.enable_semantic_retrieval,
            semantic_query=current_query if self.enable_semantic_retrieval else None,
            max_history=self.max_context_messages
        )
        return context

    def _build_messages(self, context: Dict[str, Any]) -> List[Dict[str, str]]:
        """Build message list for LLM from context."""
        messages = []

        # System message with context
        system_content = self.system_prompt

        # Add user profile info if available
        if context.get('user_profile'):
            profile = context['user_profile']
            system_content += f"\n\nUser Profile:\n"
            for key, value in profile.items():
                if key not in ['_rid', '_self', '_etag', '_attachments', '_ts']:
                    system_content += f"- {key}: {value}\n"

        # Add long-term facts if available
        if context.get('long_term_facts'):
            system_content += f"\n\nKnown facts about this user:\n"
            for fact in context['long_term_facts'][:5]:  # Top 5 facts
                fact_text = fact.get('fact', str(fact))
                system_content += f"- {fact_text}\n"

        # Add semantic context if available
        if context.get('semantic_context'):
            system_content += f"\n\nRelevant information from memory:\n"
            for item in context['semantic_context'][:3]:  # Top 3 results
                system_content += f"- {item['content']}\n"

        messages.append({"role": "system", "content": system_content})

        # Add conversation history
        if context.get('recent_history'):
            for msg in context['recent_history'][-self.max_context_messages:]:
                messages.append({
                    "role": msg['role'],
                    "content": msg['content']
                })

        return messages

    async def execute_function_call(
        self,
        user_id: str,
        session_id: str,
        user_message: str,
        functions: List[Dict[str, Any]],
        function_implementations: Dict[str, callable]
    ) -> str:
        """
        Execute a function call workflow.

        Args:
            user_id: User identifier
            session_id: Session identifier
            user_message: User's message
            functions: Function definitions
            function_implementations: Dictionary mapping function names to implementations

        Returns:
            Final response after function execution
        """
        try:
            # Store user message
            user_msg = ConversationMessage(
                role="user",
                content=user_message,
                timestamp=datetime.utcnow()
            )
            await self.memory.add_message(user_id, session_id, user_msg)

            # Build context
            context = await self._build_context(user_id, session_id, user_message)
            messages = self._build_messages(context)

            # Get function call
            function_name, function_args = await self.llm.function_call(
                messages=messages,
                functions=functions
            )

            if function_name and function_name in function_implementations:
                # Execute function
                function_impl = function_implementations[function_name]
                function_result = await function_impl(**function_args)

                # Add function result to messages
                messages.append({
                    "role": "function",
                    "name": function_name,
                    "content": str(function_result)
                })

                # Get final response
                response = await self.llm.chat_completion(
                    messages=messages,
                    temperature=0.7
                )

                assistant_message = response.choices[0].message.content

                # Store function call and result
                function_msg = ConversationMessage(
                    role="assistant",
                    content=f"Called function: {function_name}",
                    timestamp=datetime.utcnow(),
                    metadata={
                        'function_name': function_name,
                        'function_args': function_args,
                        'function_result': str(function_result)
                    }
                )
                await self.memory.add_message(user_id, session_id, function_msg)

                # Store final response
                assistant_msg = ConversationMessage(
                    role="assistant",
                    content=assistant_message,
                    timestamp=datetime.utcnow()
                )
                await self.memory.add_message(user_id, session_id, assistant_msg)

                return assistant_message

            else:
                # No function call, return regular response
                return await self.chat(user_id, session_id, user_message)

        except Exception as e:
            logger.error(f"Error executing function call: {e}")
            raise

    async def end_session(
        self,
        user_id: str,
        session_id: str
    ):
        """
        End a session and consolidate memory.

        Args:
            user_id: User identifier
            session_id: Session identifier
        """
        try:
            # Consolidate memory
            await self.memory.consolidate_memory(user_id, session_id)

            # Clear working memory
            await self.memory.clear_session(user_id, session_id)

            logger.info(f"Ended session {session_id} for user {user_id}")

        except Exception as e:
            logger.error(f"Error ending session: {e}")
            raise

    async def add_knowledge(
        self,
        user_id: str,
        content: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> bool:
        """
        Add knowledge to the agent's memory.

        Args:
            user_id: User identifier
            content: Knowledge content
            metadata: Optional metadata

        Returns:
            Success status
        """
        return await self.memory.add_knowledge(user_id, content, metadata)

    async def search_knowledge(
        self,
        user_id: str,
        query: str,
        top_k: int = 5
    ) -> List[Dict[str, Any]]:
        """
        Search agent's knowledge base.

        Args:
            user_id: User identifier
            query: Search query
            top_k: Number of results

        Returns:
            List of knowledge items
        """
        return await self.memory.search_knowledge(user_id, query, top_k)

    async def get_user_stats(
        self,
        user_id: str
    ) -> Dict[str, Any]:
        """
        Get statistics about user interactions.

        Args:
            user_id: User identifier

        Returns:
            User statistics
        """
        profile = await self.memory.cosmos.get_user_profile(user_id)
        facts = await self.memory.cosmos.get_learned_facts(user_id)

        return {
            'user_id': user_id,
            'interaction_count': profile.get('interaction_count', 0) if profile else 0,
            'first_seen': profile.get('first_seen') if profile else None,
            'last_seen': profile.get('last_seen') if profile else None,
            'learned_facts_count': len(facts),
            'profile': profile
        }

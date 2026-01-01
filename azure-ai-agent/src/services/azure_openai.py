"""
Azure OpenAI Service integration.
Provides LLM and embedding capabilities.
"""
import logging
from typing import Any, Dict, List, Optional, AsyncGenerator
from openai import AsyncAzureOpenAI
from openai.types.chat import ChatCompletion, ChatCompletionChunk

logger = logging.getLogger(__name__)


class AzureOpenAIService:
    """Azure OpenAI service for LLM and embeddings."""

    def __init__(
        self,
        endpoint: str,
        api_key: str,
        api_version: str = "2024-02-15-preview",
        deployment_name: str = "gpt-4",
        embedding_deployment: str = "text-embedding-ada-002"
    ):
        """
        Initialize Azure OpenAI service.

        Args:
            endpoint: Azure OpenAI endpoint
            api_key: Azure OpenAI API key
            api_version: API version
            deployment_name: Deployment name for chat completions
            embedding_deployment: Deployment name for embeddings
        """
        self.endpoint = endpoint
        self.api_key = api_key
        self.api_version = api_version
        self.deployment_name = deployment_name
        self.embedding_deployment = embedding_deployment

        self.client = AsyncAzureOpenAI(
            azure_endpoint=endpoint,
            api_key=api_key,
            api_version=api_version
        )

    async def chat_completion(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        functions: Optional[List[Dict[str, Any]]] = None,
        function_call: Optional[str] = None,
        stream: bool = False,
        **kwargs
    ) -> ChatCompletion | AsyncGenerator[ChatCompletionChunk, None]:
        """
        Generate chat completion.

        Args:
            messages: List of message dictionaries
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            functions: Optional function definitions for function calling
            function_call: Optional function call specification
            stream: Whether to stream the response
            **kwargs: Additional parameters

        Returns:
            ChatCompletion or async generator for streaming
        """
        try:
            params = {
                "model": self.deployment_name,
                "messages": messages,
                "temperature": temperature,
                "stream": stream,
                **kwargs
            }

            if max_tokens:
                params["max_tokens"] = max_tokens

            if functions:
                params["functions"] = functions
                if function_call:
                    params["function_call"] = function_call

            response = await self.client.chat.completions.create(**params)

            if stream:
                return response
            else:
                logger.debug(
                    f"Generated completion with {response.usage.total_tokens} tokens"
                )
                return response

        except Exception as e:
            logger.error(f"Error generating chat completion: {e}")
            raise

    async def chat_completion_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: Optional[int] = None,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        Stream chat completion responses.

        Args:
            messages: List of message dictionaries
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate

        Yields:
            Content chunks as they arrive
        """
        try:
            stream = await self.chat_completion(
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content

        except Exception as e:
            logger.error(f"Error streaming chat completion: {e}")
            raise

    async def generate_embedding(
        self,
        text: str,
        model: Optional[str] = None
    ) -> List[float]:
        """
        Generate embedding for text.

        Args:
            text: Text to embed
            model: Optional model override

        Returns:
            Embedding vector
        """
        try:
            deployment = model or self.embedding_deployment

            response = await self.client.embeddings.create(
                model=deployment,
                input=text
            )

            embedding = response.data[0].embedding
            logger.debug(f"Generated embedding with {len(embedding)} dimensions")
            return embedding

        except Exception as e:
            logger.error(f"Error generating embedding: {e}")
            raise

    async def generate_embeddings_batch(
        self,
        texts: List[str],
        model: Optional[str] = None,
        batch_size: int = 16
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed
            model: Optional model override
            batch_size: Batch size for API calls

        Returns:
            List of embedding vectors
        """
        try:
            deployment = model or self.embedding_deployment
            all_embeddings = []

            # Process in batches
            for i in range(0, len(texts), batch_size):
                batch = texts[i:i + batch_size]

                response = await self.client.embeddings.create(
                    model=deployment,
                    input=batch
                )

                embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(embeddings)

                logger.debug(f"Generated embeddings for batch {i // batch_size + 1}")

            return all_embeddings

        except Exception as e:
            logger.error(f"Error generating embeddings batch: {e}")
            raise

    async def function_call(
        self,
        messages: List[Dict[str, str]],
        functions: List[Dict[str, Any]],
        function_call: str = "auto",
        temperature: float = 0.7
    ) -> tuple[Optional[str], Optional[Dict[str, Any]]]:
        """
        Call a function using function calling.

        Args:
            messages: List of message dictionaries
            functions: Function definitions
            function_call: Function call mode ("auto", "none", or {"name": "function_name"})
            temperature: Sampling temperature

        Returns:
            Tuple of (function_name, function_arguments) or (None, None)
        """
        try:
            response = await self.chat_completion(
                messages=messages,
                functions=functions,
                function_call=function_call,
                temperature=temperature
            )

            message = response.choices[0].message

            if message.function_call:
                import json
                function_name = message.function_call.name
                function_args = json.loads(message.function_call.arguments)

                logger.debug(f"Function call: {function_name}")
                return function_name, function_args

            return None, None

        except Exception as e:
            logger.error(f"Error in function call: {e}")
            raise

    async def count_tokens(
        self,
        text: str,
        model: Optional[str] = None
    ) -> int:
        """
        Count tokens in text (approximate).

        Note: For accurate counting, use tiktoken library
        This is a simple approximation.
        """
        # Rough approximation: 1 token ≈ 4 characters for English
        return len(text) // 4

    async def summarize_text(
        self,
        text: str,
        max_length: int = 200,
        style: str = "concise"
    ) -> str:
        """
        Summarize text using LLM.

        Args:
            text: Text to summarize
            max_length: Maximum length of summary in words
            style: Summary style ("concise", "detailed", "bullet_points")

        Returns:
            Summarized text
        """
        try:
            style_instructions = {
                "concise": "Provide a brief, concise summary.",
                "detailed": "Provide a detailed summary covering key points.",
                "bullet_points": "Provide a summary in bullet points."
            }

            instruction = style_instructions.get(style, style_instructions["concise"])

            messages = [
                {
                    "role": "system",
                    "content": f"{instruction} Maximum {max_length} words."
                },
                {
                    "role": "user",
                    "content": f"Summarize the following text:\n\n{text}"
                }
            ]

            response = await self.chat_completion(
                messages=messages,
                temperature=0.3,
                max_tokens=max_length * 2  # Rough token estimate
            )

            summary = response.choices[0].message.content
            logger.debug("Generated summary")
            return summary

        except Exception as e:
            logger.error(f"Error summarizing text: {e}")
            raise

    async def extract_facts(
        self,
        text: str,
        context: Optional[str] = None
    ) -> List[str]:
        """
        Extract key facts from text.

        Args:
            text: Text to analyze
            context: Optional context for fact extraction

        Returns:
            List of extracted facts
        """
        try:
            system_prompt = "Extract key facts from the following text. Return only the facts, one per line."
            if context:
                system_prompt += f"\n\nContext: {context}"

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": text}
            ]

            response = await self.chat_completion(
                messages=messages,
                temperature=0.1
            )

            facts_text = response.choices[0].message.content
            facts = [fact.strip() for fact in facts_text.split('\n') if fact.strip()]

            logger.debug(f"Extracted {len(facts)} facts")
            return facts

        except Exception as e:
            logger.error(f"Error extracting facts: {e}")
            raise

    async def classify_intent(
        self,
        user_message: str,
        intents: List[str]
    ) -> str:
        """
        Classify user intent.

        Args:
            user_message: User's message
            intents: List of possible intents

        Returns:
            Classified intent
        """
        try:
            intents_str = ", ".join(intents)

            messages = [
                {
                    "role": "system",
                    "content": f"Classify the user's intent. Possible intents: {intents_str}. "
                               f"Return only the intent name, nothing else."
                },
                {"role": "user", "content": user_message}
            ]

            response = await self.chat_completion(
                messages=messages,
                temperature=0.1,
                max_tokens=50
            )

            intent = response.choices[0].message.content.strip()
            logger.debug(f"Classified intent: {intent}")
            return intent

        except Exception as e:
            logger.error(f"Error classifying intent: {e}")
            raise

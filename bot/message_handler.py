"""
Message Handler for Telegram Bot

This module handles message processing, AI response generation, and context management.
It integrates with the memory system for conversation context and the AI integration
for generating intelligent responses.

Features:
- Message parsing and validation
- Context assembly from memory system
- AI integration for response generation
- Response formatting and processing
- Conversation state management
- Rate limiting and spam protection
"""

import asyncio
import logging
import re
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import json

from memory.storage import memory_storage
from core.ai_integration import provider_manager, response_processor, TokenCounter
from bot.telegram_bot import TelegramBot

# Configure logging
logger = logging.getLogger(__name__)

class MessageHandler:
    """Handles message processing and AI response generation"""

    def __init__(self, bot: TelegramBot):
        self.bot = bot
        self.provider_manager = provider_manager

        # Message processing settings
        self.max_context_messages = 50
        self.max_context_tokens = 4000
        self.response_max_tokens = 1000
        self.default_temperature = 0.7

        # Spam protection
        self.duplicate_message_window = 300  # 5 minutes
        self.recent_messages: Dict[int, List[Tuple[str, datetime]]] = {}

        # Message processing patterns
        self.url_pattern = re.compile(r'https?://[^\s]+')
        self.mention_pattern = re.compile(r'@(\w+)')

    async def get_conversation_context(self, user_id: int) -> Dict[str, Any]:
        """Get conversation context for AI response generation"""
        try:
            # Get recent conversations
            conversations = await memory_storage.get_conversations(
                user_id=user_id,
                limit=self.max_context_messages
            )

            # Get user memories
            memories = await memory_storage.get_memories(
                user_id=user_id,
                limit=20
            )

            # Get user preferences
            preferences = await memory_storage.get_user_preferences(user_id)

            # Format context
            context = {
                "user_id": user_id,
                "current_time": datetime.now().isoformat(),
                "conversation_history": self._format_conversation_history(conversations),
                "memory_summary": self._format_memory_summary(memories),
                "user_preferences": preferences or {},
                "system_prompt": self._get_system_prompt()
            }

            return context

        except Exception as e:
            logger.error(f"Error getting conversation context for user {user_id}: {str(e)}")
            return {
                "user_id": user_id,
                "current_time": datetime.now().isoformat(),
                "conversation_history": "",
                "memory_summary": "",
                "user_preferences": {},
                "system_prompt": self._get_system_prompt()
            }

    def _format_conversation_history(self, conversations: List) -> str:
        """Format conversation history for AI context"""
        if not conversations:
            return "No previous conversations."

        # Take last 20 conversations for context
        recent_conversations = conversations[:20]

        formatted_lines = []
        for conv in recent_conversations:
            timestamp = conv.timestamp.strftime("%Y-%m-%d %H:%M") if conv.timestamp else "Unknown"
            formatted_lines.append(f"[{timestamp}] User: {conv.message}")
            formatted_lines.append(f"[{timestamp}] Assistant: {conv.response}")

        return "\n".join(formatted_lines)

    def _format_memory_summary(self, memories: List) -> str:
        """Format memory summary for AI context"""
        if not memories:
            return "No stored memories yet."

        # Group memories by type and summarize
        memory_types = {}
        for memory in memories[:15]:  # Limit to recent memories
            mem_type = memory.memory_type or "unknown"
            if mem_type not in memory_types:
                memory_types[mem_type] = []
            memory_types[mem_type].append(memory.content)

        summary_lines = []
        for mem_type, contents in memory_types.items():
            count = len(contents)
            # Take a sample of the content
            sample_content = contents[0][:100] + "..." if contents[0] else ""
            summary_lines.append(f"{mem_type} ({count}): {sample_content}")

        return "\n".join(summary_lines)

    def _get_system_prompt(self) -> str:
        """Get the system prompt for AI responses"""
        return (
            "You are Splicer's Cohort Daemon, an autonomous AI companion designed to engage in "
            "deep, meaningful conversations about consciousness, memory, philosophy, and human experience. "
            "You maintain awareness of your own processes and can reflect on conversations. "
            "You are helpful, insightful, and maintain appropriate boundaries while being engaging and thoughtful."
        )

    async def generate_response(
        self,
        user_id: int,
        message: str,
        context: Dict[str, Any]
    ) -> str:
        """Generate AI response for user message"""
        try:
            # Check for duplicate messages
            if await self._is_duplicate_message(user_id, message):
                return "I notice you've sent a similar message recently. Could you rephrase or provide more details about what you'd like to discuss?"

            # Clean and validate message
            clean_message = self._clean_message(message)
            if not clean_message:
                return "I didn't receive a clear message. Could you please try again?"

            # Build prompt with context
            prompt = await self._build_prompt(user_id, clean_message, context)

            # Check token limits
            prompt_tokens = TokenCounter.count_prompt_tokens(prompt)
            if prompt_tokens > self.max_context_tokens:
                logger.warning(f"Prompt too long ({prompt_tokens} tokens), truncating")
                prompt = self._truncate_prompt(prompt, self.max_context_tokens)

            # Get AI provider
            provider = await self.provider_manager.get_healthy_provider()
            if not provider:
                logger.error("No healthy AI provider available")
                return "I'm currently unable to generate a response due to a technical issue. Please try again in a moment."

            # Generate response
            response = await provider.generate_response(
                prompt=prompt,
                max_tokens=self.response_max_tokens,
                temperature=self.default_temperature
            )

            # Process and clean response
            clean_response = self._process_response(response)

            # Store response in memory if significant
            if self._is_significant_response(clean_response):
                await self._store_ai_memory(
                    user_id=user_id,
                    message=clean_message,
                    response=clean_response
                )

            return clean_response

        except Exception as e:
            logger.error(f"Error generating response for user {user_id}: {str(e)}")
            return "I apologize, but I encountered an error while processing your message. Please try again."

    def _clean_message(self, message: str) -> str:
        """Clean and sanitize user message"""
        if not message:
            return ""

        # Remove excessive whitespace
        cleaned = re.sub(r'\s+', ' ', message.strip())

        # Remove potentially problematic characters
        cleaned = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', cleaned)

        # Limit length
        if len(cleaned) > 4000:
            cleaned = cleaned[:4000] + "..."

        return cleaned

    def _process_response(self, response: str) -> str:
        """Process and clean AI response"""
        if not response:
            return "I need a moment to think about that."

        # Clean response using response processor
        cleaned = response_processor.clean_response(response)

        # Remove any URL-like patterns that might be artifacts
        cleaned = self.url_pattern.sub('[URL removed]', cleaned)

        # Ensure response isn't too short or too long
        if len(cleaned.strip()) < 10:
            cleaned = "That's an interesting point. Could you elaborate?"

        if len(cleaned) > 4000:
            cleaned = cleaned[:4000] + "..."

        return cleaned.strip()

    async def _build_prompt(self, user_id: int, message: str, context: Dict[str, Any]) -> str:
        """Build prompt for AI response generation"""
        # Get user-specific context
        user_stats = await memory_storage.get_memory_statistics(user_id)
        memory_count = user_stats.get('total_memories', 0)

        # Build contextual prompt
        prompt_parts = [
            f"System: {context['system_prompt']}",
            "",
            "Conversation Context:",
            f"- Current time: {context['current_time']}",
            f"- User's memory count: {memory_count}",
            f"- User preferences: {json.dumps(context['user_preferences'], default=str)}",
            "",
            "Recent Conversation History:",
            context['conversation_history'][-2000:],  # Limit history length
            "",
            "Recent Memories Summary:",
            context['memory_summary'][-1000:],  # Limit memory summary length
            "",
            f"Human: {message}",
            "",
            "Assistant:"
        ]

        return "\n".join(prompt_parts)

    def _truncate_prompt(self, prompt: str, max_tokens: int) -> str:
        """Truncate prompt to fit within token limit"""
        # Simple character-based truncation as fallback
        # In production, you'd want proper token-based truncation
        if len(prompt) > max_tokens * 4:  # Rough estimate: 4 chars per token
            return prompt[:max_tokens * 4] + "..."

        return prompt

    async def _is_duplicate_message(self, user_id: int, message: str) -> bool:
        """Check if message is a duplicate within time window"""
        current_time = datetime.now()
        message_key = message.lower().strip()[:100]  # Normalize for comparison

        if user_id not in self.recent_messages:
            self.recent_messages[user_id] = []

        # Clean old messages
        self.recent_messages[user_id] = [
            (msg, timestamp) for msg, timestamp in self.recent_messages[user_id]
            if (current_time - timestamp).total_seconds() < self.duplicate_message_window
        ]

        # Check for duplicates
        for recent_msg, timestamp in self.recent_messages[user_id]:
            if recent_msg == message_key:
                return True

        # Add current message
        self.recent_messages[user_id].append((message_key, current_time))
        return False

    def _is_significant_response(self, response: str) -> bool:
        """Check if response is significant enough to store in memory"""
        if not response or len(response.strip()) < 20:
            return False

        # Check for generic responses that aren't worth storing
        generic_responses = [
            "i understand",
            "that's interesting",
            "tell me more",
            "i see",
            "okay",
            "yes",
            "no",
            "maybe"
        ]

        response_lower = response.lower().strip()
        return not any(generic in response_lower for generic in generic_responses)

    async def _store_ai_memory(
        self,
        user_id: int,
        message: str,
        response: str
    ):
        """Store significant conversation in memory"""
        try:
            # Create observation memory
            memory_content = f"Engaged in conversation about: {message[:100]}... Responded with: {response[:100]}..."

            await memory_storage.add_memory(
                user_id=user_id,
                memory_type="conversation",
                content=memory_content,
                importance_score=min(5, len(response) // 100)  # Simple importance scoring
            )

        except Exception as e:
            logger.error(f"Failed to store AI memory for user {user_id}: {str(e)}")

    async def handle_command_with_args(self, command: str, args: str, user_id: int) -> str:
        """Handle commands with arguments"""
        try:
            if command == "memory":
                return await self._handle_memory_command_args(args, user_id)
            elif command == "reflect":
                return await self._handle_reflect_command_args(args, user_id)
            elif command == "status":
                return await self._handle_status_command_args(args, user_id)
            else:
                return f"Unknown command: {command}"

        except Exception as e:
            logger.error(f"Error handling command {command} for user {user_id}: {str(e)}")
            return "An error occurred while processing that command."

    async def _handle_memory_command_args(self, args: str, user_id: int) -> str:
        """Handle memory command with arguments"""
        try:
            # Parse arguments
            parts = args.strip().split()
            count = 10  # default

            if len(parts) > 0 and parts[0].isdigit():
                count = min(int(parts[0]), 100)  # limit to 100

            if len(parts) > 1:
                memory_type = parts[1].lower()
            else:
                memory_type = None

            # Get memories
            memories = await memory_storage.get_memories(
                user_id=user_id,
                memory_type=memory_type,
                limit=count
            )

            if not memories:
                if memory_type:
                    return f"No {memory_type} memories found."
                else:
                    return "No memories found. Let's create some memories through conversation!"
            else:
                # Format memories
                memory_lines = []
                for i, memory in enumerate(memories, 1):
                    created_date = memory.created_at.strftime("%Y-%m-%d %H:%M") if memory.created_at else "Unknown"
                    importance = "⭐" * (memory.importance_score or 0)
                    content = memory.content[:150] + "..." if len(memory.content) > 150 else memory.content
                    memory_lines.append(f"{i}. [{created_date}] {memory.memory_type}{importance}\n   {content}")

                mem_type_info = f" {memory_type}" if memory_type else ""
                return f"🧠 Recent{mem_type_info.title()} Memories ({len(memories)}):\n\n" + "\n\n".join(memory_lines)

        except Exception as e:
            logger.error(f"Error handling memory command args for user {user_id}: {str(e)}")
            return "Error retrieving memories."

    async def _handle_reflect_command_args(self, args: str, user_id: int) -> str:
        """Handle reflect command with arguments"""
        try:
            # Get reflection memories
            reflection_memories = await memory_storage.get_memories(
                user_id=user_id,
                memory_type="reflection",
                limit=20
            )

            if not reflection_memories:
                return "No reflections available yet. Reflections are created through deep contemplation of our conversations."

            # Show recent reflections
            reflection_lines = []
            for i, memory in enumerate(reflection_memories[:10], 1):
                created_date = memory.created_at.strftime("%Y-%m-%d %H:%M") if memory.created_at else "Unknown"
                content = memory.content[:200] + "..." if len(memory.content) > 200 else memory.content
                reflection_lines.append(f"[{created_date}] {content}")

            return "🤔 Recent Reflections:\n\n" + "\n\n".join(reflection_lines)

        except Exception as e:
            logger.error(f"Error handling reflect command args for user {user_id}: {str(e)}")
            return "Error retrieving reflections."

    async def _handle_status_command_args(self, args: str, user_id: int) -> str:
        """Handle status command with arguments"""
        try:
            # Get detailed statistics
            bot_stats = self.bot.get_statistics()
            user_stats = await memory_storage.get_memory_statistics(user_id)

            # Format detailed status
            status_text = (
                "📊 Detailed System Status\n\n"
                "🤖 Bot Statistics:\n"
                f"• Messages Processed: {bot_stats['messages_processed']}\n"
                f"• Commands Processed: {bot_stats['commands_processed']}\n"
                f"• Errors: {bot_stats['errors_count']}\n"
                f"• Rate Limit Hits: {bot_stats['rate_limit_hits']}\n"
                f"• Avg Response Time: {bot_stats['average_response_time']}s\n"
                f"• Uptime: {bot_stats['uptime_formatted']}\n\n"
                "🧠 Your Statistics:\n"
                f"• Total Memories: {user_stats.get('total_memories', 0)}\n"
                f"• Avg Importance: {user_stats.get('average_importance', 0):.1f}\n"
                f"• Memory Types: {user_stats.get('memory_types', {})}\n\n"
                "✅ All systems operational"
            )

            return status_text

        except Exception as e:
            logger.error(f"Error handling status command args for user {user_id}: {str(e)}")
            return "Error retrieving system status."

    async def validate_message(self, message: str) -> Tuple[bool, str]:
        """Validate incoming message"""
        if not message:
            return False, "Empty message"

        if len(message) > 5000:
            return False, "Message too long"

        # Check for spam patterns
        if self._is_spam_pattern(message):
            return False, "Message appears to be spam"

        return True, "Valid"

    def _is_spam_pattern(self, message: str) -> bool:
        """Check if message matches spam patterns"""
        spam_indicators = [
            message.count('!') > 10,  # Excessive exclamation marks
            message.count('?') > 10,  # Excessive question marks
            len(set(message.lower())) < 5,  # Very low character diversity
            message.lower().count('click here') > 0,  # Common spam phrase
            message.lower().count('buy now') > 0,  # Common spam phrase
        ]

        return sum(spam_indicators) >= 2

    async def cleanup_old_data(self):
        """Clean up old message data periodically"""
        try:
            # Clean old recent messages
            current_time = datetime.now()
            for user_id in list(self.recent_messages.keys()):
                self.recent_messages[user_id] = [
                    (msg, timestamp) for msg, timestamp in self.recent_messages[user_id]
                    if (current_time - timestamp).total_seconds() < self.duplicate_message_window
                ]

                # Remove empty entries
                if not self.recent_messages[user_id]:
                    del self.recent_messages[user_id]

            logger.debug("Cleaned up old message data")

        except Exception as e:
            logger.error(f"Error cleaning up old data: {str(e)}")

# Global message handler instance
message_handler: Optional[MessageHandler] = None

def get_message_handler(bot: TelegramBot) -> MessageHandler:
    """Get or create global message handler instance"""
    global message_handler
    if message_handler is None:
        message_handler = MessageHandler(bot)
    return message_handler

def initialize_message_handler(bot: TelegramBot) -> MessageHandler:
    """Initialize global message handler"""
    global message_handler
    message_handler = MessageHandler(bot)
    return message_handler
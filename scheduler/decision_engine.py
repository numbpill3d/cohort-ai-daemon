"""
Decision Engine for Cohort AI Daemon Scheduler

This module implements the rule-based + LLM-augmented decision-making logic
for the autonomous scheduler. It evaluates user activity, conversation context,
and applies configurable rules enhanced by AI analysis to decide whether to
initiate contact with users.

Features:
- Rule-based decision framework with configurable rules
- LLM-augmented analysis using AI integration layer
- Memory analysis for context and relevance scoring
- User preference consideration in decisions
- Decision confidence scoring and thresholds
- Comprehensive decision logging and rationale tracking
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple, Callable
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
import json

from memory.storage import memory_storage
from memory.context_manager import context_manager, ContextType
from core.ai_integration import provider_manager
from scheduler.scheduler import DecisionResult

# Configure logging
logger = logging.getLogger(__name__)

class DecisionRule(Enum):
    """Built-in decision rules"""
    USER_ACTIVITY_LEVEL = "user_activity_level"
    CONVERSATION_RECENCY = "conversation_recency"
    CONVERSATION_SENTIMENT = "conversation_sentiment"
    BUSINESS_HOURS = "business_hours"
    USER_PREFERENCES = "user_preferences"
    ENGAGEMENT_SCORE = "engagement_score"
    MEMORY_IMPORTANCE = "memory_importance"

@dataclass
class RuleConfig:
    """Configuration for a decision rule"""
    rule_type: DecisionRule
    enabled: bool = True
    weight: float = 1.0
    threshold: float = 0.5
    parameters: Dict[str, Any] = field(default_factory=dict)

@dataclass
class DecisionContext:
    """Context for decision-making"""
    user_id: int
    user_activity_score: float = 0.0
    last_conversation_time: Optional[datetime] = None
    conversation_sentiment: float = 0.0
    user_preferences: Dict[str, Any] = field(default_factory=dict)
    engagement_score: float = 0.0
    memory_importance_score: float = 0.0
    business_hours_active: bool = False
    recent_memories: List[Dict[str, Any]] = field(default_factory=list)
    conversation_context: str = ""

@dataclass
class DecisionOutcome:
    """Result of decision-making process"""
    decision: DecisionResult
    confidence: float
    rationale: str
    rule_scores: Dict[str, float] = field(default_factory=dict)
    llm_analysis: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

class DecisionEngine:
    """Rule-based + LLM-augmented decision engine"""

    def __init__(self):
        self.rules: Dict[DecisionRule, RuleConfig] = {}
        self._setup_default_rules()

        # AI integration
        self.ai_provider = None

        # Decision thresholds
        self.contact_threshold = 0.7
        self.skip_threshold = 0.3

        # Caching
        self.decision_cache: Dict[int, Tuple[DecisionOutcome, datetime]] = {}
        self.cache_ttl_minutes = 15

        logger.info("DecisionEngine initialized")

    def _setup_default_rules(self):
        """Setup default decision rules"""
        self.rules = {
            DecisionRule.USER_ACTIVITY_LEVEL: RuleConfig(
                rule_type=DecisionRule.USER_ACTIVITY_LEVEL,
                enabled=True,
                weight=0.25,
                threshold=0.6,
                parameters={"active_days_window": 7, "min_interactions": 3}
            ),
            DecisionRule.CONVERSATION_RECENCY: RuleConfig(
                rule_type=DecisionRule.CONVERSATION_RECENCY,
                enabled=True,
                weight=0.20,
                threshold=0.5,
                parameters={"max_days_old": 3}
            ),
            DecisionRule.CONVERSATION_SENTIMENT: RuleConfig(
                rule_type=DecisionRule.CONVERSATION_SENTIMENT,
                enabled=True,
                weight=0.15,
                threshold=0.4,
                parameters={"sentiment_boost_threshold": 0.7}
            ),
            DecisionRule.BUSINESS_HOURS: RuleConfig(
                rule_type=DecisionRule.BUSINESS_HOURS,
                enabled=True,
                weight=0.10,
                threshold=0.8,
                parameters={"business_hours": {"start": 9, "end": 18, "timezone": "UTC"}}
            ),
            DecisionRule.USER_PREFERENCES: RuleConfig(
                rule_type=DecisionRule.USER_PREFERENCES,
                enabled=True,
                weight=0.15,
                threshold=0.5,
                parameters={"respect_do_not_disturb": True}
            ),
            DecisionRule.ENGAGEMENT_SCORE: RuleConfig(
                rule_type=DecisionRule.ENGAGEMENT_SCORE,
                enabled=True,
                weight=0.10,
                threshold=0.5,
                parameters={"engagement_window_days": 30}
            ),
            DecisionRule.MEMORY_IMPORTANCE: RuleConfig(
                rule_type=DecisionRule.MEMORY_IMPORTANCE,
                enabled=True,
                weight=0.05,
                threshold=0.6,
                parameters={"importance_boost_threshold": 8}
            )
        }

    async def make_decision(self, user_id: int) -> DecisionResult:
        """
        Make contact decision for a user

        Args:
            user_id: ID of the user

        Returns:
            Decision result (CONTACT, NO_CONTACT, or SKIP)
        """
        try:
            # Check cache first
            cached_decision = self._get_cached_decision(user_id)
            if cached_decision:
                logger.debug(f"Using cached decision for user {user_id}")
                return cached_decision.decision

            # Gather decision context
            context = await self._gather_decision_context(user_id)

            # Apply rule-based scoring
            rule_scores = await self._apply_rules(context)

            # Calculate overall score
            overall_score = sum(
                score * self.rules[rule].weight
                for rule, score in rule_scores.items()
                if self.rules[rule].enabled
            )

            # Normalize score
            total_weight = sum(rule_config.weight for rule_config in self.rules.values() if rule_config.enabled)
            if total_weight > 0:
                overall_score /= total_weight

            # LLM analysis for nuanced decisions
            llm_analysis = await self._perform_llm_analysis(context, rule_scores, overall_score)

            # Make final decision
            decision, confidence = self._calculate_final_decision(overall_score, context, llm_analysis)

            # Create outcome
            outcome = DecisionOutcome(
                decision=decision,
                confidence=confidence,
                rationale=self._generate_rationale(decision, overall_score, rule_scores),
                rule_scores=rule_scores,
                llm_analysis=llm_analysis,
                metadata={
                    "overall_score": overall_score,
                    "context_summary": self._summarize_context(context),
                    "decision_timestamp": datetime.now().isoformat()
                }
            )

            # Cache decision
            self._cache_decision(user_id, outcome)

            # Log decision
            await self._log_decision(user_id, outcome)

            logger.info(f"Decision for user {user_id}: {decision.value} (confidence: {confidence:.2f})")
            return decision

        except Exception as e:
            logger.error(f"Error making decision for user {user_id}: {str(e)}", exc_info=True)
            # Default to no contact on error
            return DecisionResult.NO_CONTACT

    async def _gather_decision_context(self, user_id: int) -> DecisionContext:
        """Gather context information for decision-making"""
        context = DecisionContext(user_id=user_id)

        # Get user activity score
        context.user_activity_score = await self._calculate_user_activity_score(user_id)

        # Get last conversation time
        context.last_conversation_time = await self._get_last_conversation_time(user_id)

        # Get conversation sentiment
        context.conversation_sentiment = await self._analyze_conversation_sentiment(user_id)

        # Get user preferences
        context.user_preferences = await memory_storage.get_user_preferences(user_id) or {}

        # Get engagement score
        context.engagement_score = await self._calculate_engagement_score(user_id)

        # Get memory importance score
        context.memory_importance_score = await self._calculate_memory_importance_score(user_id)

        # Check business hours
        context.business_hours_active = self._is_business_hours()

        # Get recent memories
        context.recent_memories = await self._get_recent_memories(user_id)

        # Get conversation context
        context.conversation_context = await self._get_conversation_context(user_id)

        return context

    async def _calculate_user_activity_score(self, user_id: int) -> float:
        """Calculate user activity score based on recent interactions"""
        try:
            # Get conversations from last 7 days
            week_ago = datetime.now() - timedelta(days=7)
            conversations = await memory_storage.get_conversations(user_id, limit=50)

            recent_conversations = [c for c in conversations if c.timestamp > week_ago]

            if not recent_conversations:
                return 0.0

            # Score based on frequency and recency
            days_with_activity = len(set(c.timestamp.date() for c in recent_conversations))
            total_interactions = len(recent_conversations)

            # Normalize to 0-1 scale
            activity_score = min(1.0, (days_with_activity * 0.3 + total_interactions * 0.1))
            return activity_score

        except Exception as e:
            logger.error(f"Error calculating user activity score for {user_id}: {str(e)}")
            return 0.0

    async def _get_last_conversation_time(self, user_id: int) -> Optional[datetime]:
        """Get timestamp of last conversation"""
        try:
            conversations = await memory_storage.get_conversations(user_id, limit=1)
            if conversations:
                return conversations[0].timestamp
            return None
        except Exception as e:
            logger.error(f"Error getting last conversation time for {user_id}: {str(e)}")
            return None

    async def _analyze_conversation_sentiment(self, user_id: int) -> float:
        """Analyze sentiment of recent conversations"""
        try:
            conversations = await memory_storage.get_conversations(user_id, limit=10)

            if not conversations:
                return 0.5  # Neutral

            # Simple sentiment analysis based on message content
            # In a real implementation, this would use NLP libraries
            positive_words = ['good', 'great', 'excellent', 'happy', 'positive', 'yes', 'sure', 'okay']
            negative_words = ['bad', 'terrible', 'sad', 'negative', 'no', 'sorry', 'problem']

            total_sentiment = 0.0
            for conv in conversations:
                message_lower = conv.message.lower()
                pos_count = sum(1 for word in positive_words if word in message_lower)
                neg_count = sum(1 for word in negative_words if word in message_lower)

                # Simple sentiment score: positive - negative
                sentiment = (pos_count - neg_count) / max(1, len(message_lower.split()))
                total_sentiment += sentiment

            avg_sentiment = total_sentiment / len(conversations)

            # Normalize to 0-1 scale (0.5 = neutral)
            normalized_sentiment = 0.5 + (avg_sentiment * 0.5)
            return max(0.0, min(1.0, normalized_sentiment))

        except Exception as e:
            logger.error(f"Error analyzing conversation sentiment for {user_id}: {str(e)}")
            return 0.5

    async def _calculate_engagement_score(self, user_id: int) -> float:
        """Calculate user engagement score"""
        try:
            # Get conversations from last 30 days
            month_ago = datetime.now() - timedelta(days=30)
            conversations = await memory_storage.get_conversations(user_id, limit=100)

            recent_conversations = [c for c in conversations if c.timestamp > month_ago]

            if not recent_conversations:
                return 0.0

            # Engagement based on conversation frequency and depth
            total_conversations = len(recent_conversations)
            avg_message_length = sum(len(c.message) for c in recent_conversations) / total_conversations

            # Score: normalize to 0-1
            engagement_score = min(1.0, (total_conversations * 0.1 + avg_message_length * 0.001))
            return engagement_score

        except Exception as e:
            logger.error(f"Error calculating engagement score for {user_id}: {str(e)}")
            return 0.0

    async def _calculate_memory_importance_score(self, user_id: int) -> float:
        """Calculate average importance of recent memories"""
        try:
            memories = await memory_storage.get_memories(user_id, limit=20)

            if not memories:
                return 0.0

            # Average importance score (normalized to 0-1)
            avg_importance = sum(m.importance_score or 5 for m in memories) / len(memories)
            return avg_importance / 10.0

        except Exception as e:
            logger.error(f"Error calculating memory importance score for {user_id}: {str(e)}")
            return 0.0

    def _is_business_hours(self) -> bool:
        """Check if current time is within business hours"""
        now = datetime.now()
        config = self.rules[DecisionRule.BUSINESS_HOURS].parameters

        start_hour = config.get("business_hours", {}).get("start", 9)
        end_hour = config.get("business_hours", {}).get("end", 18)

        return start_hour <= now.hour < end_hour

    async def _get_recent_memories(self, user_id: int) -> List[Dict[str, Any]]:
        """Get recent memories for context"""
        try:
            memories = await memory_storage.get_memories(user_id, limit=5)
            return [
                {
                    "type": m.memory_type,
                    "content": m.content[:100] + "..." if len(m.content) > 100 else m.content,
                    "importance": m.importance_score,
                    "created_at": m.created_at.isoformat()
                }
                for m in memories
            ]
        except Exception as e:
            logger.error(f"Error getting recent memories for {user_id}: {str(e)}")
            return []

    async def _get_conversation_context(self, user_id: int) -> str:
        """Get recent conversation context"""
        try:
            conversations = await memory_storage.get_conversations(user_id, limit=3)
            context_parts = []

            for conv in conversations:
                context_parts.append(f"User: {conv.message}")
                if conv.response:
                    context_parts.append(f"Assistant: {conv.response}")

            return "\n".join(context_parts)
        except Exception as e:
            logger.error(f"Error getting conversation context for {user_id}: {str(e)}")
            return ""

    async def _apply_rules(self, context: DecisionContext) -> Dict[DecisionRule, float]:
        """Apply all enabled rules and return scores"""
        rule_scores = {}

        for rule_type, rule_config in self.rules.items():
            if not rule_config.enabled:
                continue

            try:
                score = await self._apply_single_rule(rule_type, rule_config, context)
                rule_scores[rule_type] = score
            except Exception as e:
                logger.error(f"Error applying rule {rule_type.value}: {str(e)}")
                rule_scores[rule_type] = 0.0

        return rule_scores

    async def _apply_single_rule(self, rule_type: DecisionRule, config: RuleConfig, context: DecisionContext) -> float:
        """Apply a single decision rule"""
        if rule_type == DecisionRule.USER_ACTIVITY_LEVEL:
            return context.user_activity_score

        elif rule_type == DecisionRule.CONVERSATION_RECENCY:
            if not context.last_conversation_time:
                return 0.0

            days_since_last = (datetime.now() - context.last_conversation_time).days
            max_days = config.parameters.get("max_days_old", 3)

            # Higher score for more recent conversations
            return max(0.0, 1.0 - (days_since_last / max_days))

        elif rule_type == DecisionRule.CONVERSATION_SENTIMENT:
            # Sentiment above threshold gets boost
            threshold = config.parameters.get("sentiment_boost_threshold", 0.7)
            if context.conversation_sentiment > threshold:
                return 1.0
            return context.conversation_sentiment

        elif rule_type == DecisionRule.BUSINESS_HOURS:
            return 1.0 if context.business_hours_active else 0.0

        elif rule_type == DecisionRule.USER_PREFERENCES:
            # Check for do-not-disturb preferences
            if config.parameters.get("respect_do_not_disturb", True):
                dnd_mode = context.user_preferences.get("do_not_disturb", False)
                contact_frequency = context.user_preferences.get("contact_frequency", "normal")

                if dnd_mode:
                    return 0.0

                # Adjust based on frequency preference
                if contact_frequency == "low":
                    return 0.3
                elif contact_frequency == "high":
                    return 0.8

            return 0.5

        elif rule_type == DecisionRule.ENGAGEMENT_SCORE:
            return context.engagement_score

        elif rule_type == DecisionRule.MEMORY_IMPORTANCE:
            threshold = config.parameters.get("importance_boost_threshold", 8)
            return 1.0 if context.memory_importance_score > (threshold / 10.0) else 0.5

        return 0.5  # Default neutral score

    async def _perform_llm_analysis(self, context: DecisionContext, rule_scores: Dict[DecisionRule, float],
                                   overall_score: float) -> Optional[str]:
        """Perform LLM analysis for nuanced decision making"""
        try:
            if not self.ai_provider:
                self.ai_provider = await provider_manager.get_healthy_provider()
                if not self.ai_provider:
                    return None

            # Prepare analysis prompt
            prompt = f"""Analyze whether to initiate contact with this user based on their recent activity and context.
            Provide a brief analysis (2-3 sentences) and a recommendation.

            User Context:
            - Activity Score: {context.user_activity_score:.2f}
            - Last Conversation: {context.last_conversation_time.strftime('%Y-%m-%d %H:%M') if context.last_conversation_time else 'Never'}
            - Sentiment Score: {context.conversation_sentiment:.2f}
            - Engagement Score: {context.engagement_score:.2f}
            - Business Hours: {'Yes' if context.business_hours_active else 'No'}
            - Overall Rule Score: {overall_score:.2f}

            Recent Conversation:
            {context.conversation_context or 'No recent conversations'}

            Recent Memories:
            {json.dumps(context.recent_memories, indent=2)}

            Analysis:"""

            analysis = await self.ai_provider.generate_response(
                prompt,
                max_tokens=150,
                temperature=0.3
            )

            return analysis.strip()

        except Exception as e:
            logger.error(f"Error performing LLM analysis: {str(e)}")
            return None

    def _calculate_final_decision(self, overall_score: float, context: DecisionContext,
                                 llm_analysis: Optional[str]) -> Tuple[DecisionResult, float]:
        """Calculate final decision based on scores and context"""

        # Check for forced no-contact conditions
        if not context.business_hours_active and self.rules[DecisionRule.BUSINESS_HOURS].enabled:
            return DecisionResult.SKIP, 0.9

        if context.user_preferences.get("do_not_disturb"):
            return DecisionResult.NO_CONTACT, 0.9

        # Apply thresholds
        if overall_score >= self.contact_threshold:
            confidence = min(1.0, overall_score)
            return DecisionResult.CONTACT, confidence
        elif overall_score <= self.skip_threshold:
            confidence = 1.0 - overall_score
            return DecisionResult.SKIP, confidence
        else:
            # Borderline case - use LLM analysis if available
            if llm_analysis and "recommend" in llm_analysis.lower():
                if "contact" in llm_analysis.lower() and "not" not in llm_analysis.lower():
                    return DecisionResult.CONTACT, 0.6
                elif "wait" in llm_analysis.lower() or "later" in llm_analysis.lower():
                    return DecisionResult.SKIP, 0.6

            return DecisionResult.NO_CONTACT, 0.5

    def _generate_rationale(self, decision: DecisionResult, overall_score: float,
                           rule_scores: Dict[DecisionRule, float]) -> str:
        """Generate human-readable rationale for the decision"""
        rule_explanations = []

        for rule_type, score in rule_scores.items():
            rule_config = self.rules[rule_type]
            if rule_config.enabled and score > 0.5:
                rule_explanations.append(f"{rule_type.value}: {score:.2f}")

        rationale_parts = [
            f"Decision: {decision.value}",
            f"Overall Score: {overall_score:.2f}",
            f"Key Factors: {', '.join(rule_explanations)}"
        ]

        return " | ".join(rationale_parts)

    def _get_cached_decision(self, user_id: int) -> Optional[DecisionOutcome]:
        """Get cached decision if still valid"""
        if user_id in self.decision_cache:
            outcome, timestamp = self.decision_cache[user_id]
            if datetime.now() - timestamp < timedelta(minutes=self.cache_ttl_minutes):
                return outcome

        return None

    def _cache_decision(self, user_id: int, outcome: DecisionOutcome):
        """Cache decision outcome"""
        self.decision_cache[user_id] = (outcome, datetime.now())

        # Clean old cache entries
        cutoff = datetime.now() - timedelta(minutes=self.cache_ttl_minutes * 2)
        self.decision_cache = {
            uid: (outcome, ts)
            for uid, (outcome, ts) in self.decision_cache.items()
            if ts > cutoff
        }

    async def _log_decision(self, user_id: int, outcome: DecisionOutcome):
        """Log decision to memory system"""
        try:
            metadata = {
                "decision": outcome.decision.value,
                "confidence": outcome.confidence,
                "overall_score": outcome.metadata.get("overall_score", 0),
                "rule_scores": outcome.rule_scores,
                "llm_analysis": outcome.llm_analysis
            }

            await memory_storage.log_event(
                event_type="decision_made",
                description=f"Decision for user {user_id}: {outcome.rationale}",
                metadata=metadata
            )
        except Exception as e:
            logger.error(f"Error logging decision for user {user_id}: {str(e)}")

    def _summarize_context(self, context: DecisionContext) -> str:
        """Create summary of decision context"""
        return f"Activity: {context.user_activity_score:.2f}, Engagement: {context.engagement_score:.2f}, Sentiment: {context.conversation_sentiment:.2f}"

    def configure_rule(self, rule_type: DecisionRule, enabled: bool = None, weight: float = None,
                      threshold: float = None, parameters: Dict[str, Any] = None):
        """Configure a decision rule"""
        if rule_type not in self.rules:
            raise ValueError(f"Unknown rule type: {rule_type}")

        config = self.rules[rule_type]
        if enabled is not None:
            config.enabled = enabled
        if weight is not None:
            config.weight = weight
        if threshold is not None:
            config.threshold = threshold
        if parameters is not None:
            config.parameters.update(parameters)

        logger.info(f"Configured rule {rule_type.value}: enabled={config.enabled}, weight={config.weight}")

    def get_rule_config(self) -> Dict[str, Dict[str, Any]]:
        """Get current rule configuration"""
        return {
            rule_type.value: {
                "enabled": config.enabled,
                "weight": config.weight,
                "threshold": config.threshold,
                "parameters": config.parameters
            }
            for rule_type, config in self.rules.items()
        }

    async def is_healthy(self) -> bool:
        """Check health of decision engine"""
        try:
            # Check if we can access memory storage
            test_memories = await memory_storage.get_memories(user_id=1, limit=1)
            return True
        except Exception as e:
            logger.error(f"Decision engine health check failed: {str(e)}")
            return False

# Global decision engine instance
decision_engine = DecisionEngine()

# Data Flow Design for Splicer's Cohort

## Core Data Flow Pathways

### 1. Message Ingestion
**Trigger:** Telegram bot receives message  
**Path:**  
```
Telegram Bot → /chat endpoint → Database (Conversations)  
→ AFC Decision Engine → (Optional: User Message)
```

### 2. Memory Management Cycle
**Trigger:** Scheduler (20-30 min interval)  
**Path:**  
```
Scheduler → Database (Conversation length check)  
→ Memory Service → Compression (Gzip)  
→ Database (Memories) → Reflection Loop
```

### 3. Reflection Process
**Trigger:** After memory compression completion  
**Path:**  
```
Memory Service → Reflection Loop → Database (Events)  
→ AFC Rule Engine → (Optional: User Engagement)
```

### 4. AFC Decision Loop
**Continuous Operation:**  
```
AFC Engine → Analyze conversation/memories →  
    ➔ Rule-based triggers (e.g., 5+ messages)  
    ➔ LLM-augmented analysis (Claude/GPT fallback)  
→ Determines if/when to send user messages
```

## System States Diagram
```mermaid
stateDiagram HB
    [*] --> "Message Received"  
    "Message Received" --> "Store in Conversations"  
    "Store in Conversations" --> "AFC Analysis"  
    "AFC Analysis" --> {"Send User Message" / "No Action"}  
    "AFC Analysis" --> "Scheduler Trigger"  
    "Scheduler Trigger" --> "Memory Compression"  
    "Memory Compression" --> "Update Memories"  
    "Update Memories" --> "Reflection Storage"  
    "Reflection Storage" --> "AFC Feedback Loop"
```

## Key Process Flows

### Scheduler Loop (20-30 min cycle)
1. Check for conversations needing summarization (>100 lines)
2. Trigger memory compression for eligible conversations
3. Schedule reflection storage
4. Perform system health checks

### AFC Decision Engine
- **Rule-based triggers:**  
  - Consecutive messages without response  
  - Specific keywords detected  
  - Conversation depth threshold  
- **LLM-augmented analysis:**  
  - Contextual understanding via Claude/GPT  
  - Sentiment analysis for engagement timing  
  - Knowledge gap detection for user queries  

## Compression Integration
- **Application-layer compression:**  
  - Delta compression between memory versions  
  - Gzip at level 6 for balance between speed/size  
- **Storage optimization:**  
  - Store compression metadata with memory entries  
  - Threshold-based compression (only compress >100 lines)

<line_count>89</line_count>
</write_to_file>

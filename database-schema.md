# Database Schema Design for Splicer's Cohort

## Tables

### Users
| Column        | Type         | Constraints          |
|---------------|--------------|----------------------|
| id            | INTEGER      | PRIMARY KEY          |
| username      | VARCHAR(50)  | UNIQUE, NOT NULL     |
| hashed_password| TEXT         | NOT NULL             |
| created_at    | TIMESTAMP    | DEFAULT CURRENT_TIME |

### Conversations
| Column        | Type         | Constraints          |
|---------------|--------------|----------------------|
| id            | INTEGER      | PRIMARY KEY          |
| user_id       | INTEGER      | FOREIGN KEY (Users)  |
| content       | TEXT         | NOT NULL             |
| timestamp     | TIMESTAMP    | DEFAULT CURRENT_TIME |
| is_deleted    | BOOLEAN      | DEFAULT FALSE        |

### Memories
| Column            | Type         | Constraints          |
|-------------------|--------------|----------------------|
| id                | INTEGER      | PRIMARY KEY          |
| conversation_id   | INTEGER      | FOREIGN KEY (Conversations) |
| summarized_content| TEXT         | NOT NULL             |
| compression_metadata | TEXT      |                      |
| created_at        | TIMESTAMP    | DEFAULT CURRENT_TIME |

### Events
| Column            | Type         | Constraints          |
|-------------------|--------------|----------------------|
| id                | INTEGER      | PRIMARY KEY          |
| event_type        | VARCHAR(50)  | NOT NULL             |
| timestamp         | TIMESTAMP    | DEFAULT CURRENT_TIME |
| description       | TEXT         |                      |
| conversation_id   | INTEGER      | FOREIGN KEY (Conversations) |

## Relationships
- 1:M Users → Conversations (one user has many conversations)
- 1:M Conversations → Memories (one conversation can have many memories)
- M:M Memories/events can relate to multiple conversations
- 1:M Conversations → Events (one conversation can have many events)

## Indexes
- Users.username (unique)
- Conversations.user_id (foreign key)
- Memories.conversation_id (foreign key)
- Events.conversation_id (foreign key)
- Events.timestamp (for efficient time-range queries)
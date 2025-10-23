# API Endpoint Specification for Splicer's Cohort

## 1. POST /chat
**Purpose:** Handle user messages and store conversations
**Authentication:** Basic Auth (hashed username/password)
**Request Body:**
```json
{
  "message": "string",
  "user_id": "integer"
}
**Response:**
```json
{
  "status": "success",
  "conversation_id": "integer"
}
```

## 2. GET/PUT /memory/{id}
**Purpose:** Retrieve or reflect on memory entries
**Authentication:** Basic Auth
**GET Request:**
- Path parameter: `id` (memory ID)
**GET Response:**
```json
{
  "summary": "string",
  "compression_used": "boolean",
  "original_content": "text"
}
**PUT Request:**
- Body: `{ "new_summary": "string" }`
**Response:** Updated memory entry

## 3. POST /reflect
**Purpose:** Save daemon reflection with compression
**Authentication:** Basic Auth
**Request Body:**
```json
{
  "compression_method": "gzip|none",
  "notes": "string",
  "memory_id": "integer"
}
**Response:**
```json
{
  "status": "saved",
  "compression_stats": { "original_size": "kb", "compressed_size": "kb" }
}
```

## 4. GET /status
**Purpose:** System health check
**Authentication:** None
**Response:**
```json
{
  "version": "string",
  "memory_usage": "mb",
  "db_connections": "integer",
  "last_reflection": "timestamp"
}
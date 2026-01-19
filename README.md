# Data Agent - Multi-Agent SQL Chat System

A production-quality, multi-agent backend system that allows users to chat with any SQL database using natural language.

## Architecture Overview

Data Agent uses a **deterministic orchestrated multi-agent architecture** where each agent has a specific responsibility and explicit input/output contracts.

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              ORCHESTRATOR                                    │
│                         (Deterministic Control)                              │
└─────────────────────────────────────────────────────────────────────────────┘
                                    │
        ┌───────────────────────────┼───────────────────────────┐
        ▼                           ▼                           ▼
┌───────────────┐          ┌───────────────┐          ┌───────────────┐
│    Schema     │          │    Query      │          │     SQL       │
│   Discovery   │─────────▶│    Intent     │─────────▶│  Generation   │
└───────────────┘          └───────────────┘          └───────────────┘
                                                              │
                                                              ▼
┌───────────────┐          ┌───────────────┐          ┌───────────────┐
│ Visualization │◀─────────│    Result     │◀─────────│    Query      │
│     Agent     │          │   Analyzer    │          │   SAFETY ██   │
└───────────────┘          └───────────────┘          └───────────────┘
                                                              │
                                                              ▼
                                                    ┌───────────────┐
                                                    │    Query      │
                                                    │   Executor    │
                                                    └───────────────┘
```

## Key Design Principles

1. **Deterministic Orchestration**: No autonomous loops - the orchestrator explicitly controls execution order
2. **Hard Safety Gate**: SQL execution ONLY proceeds after explicit safety approval
3. **Clear Contracts**: Every agent has typed Pydantic input/output schemas
4. **Separation of Concerns**: Each agent handles one responsibility
5. **Production Ready**: Proper logging, error handling, and security

## Agent Responsibilities

| Agent | Responsibility | Input | Output |
|-------|---------------|-------|--------|
| **Orchestrator** | Pipeline control, state management | User message | Complete response |
| **Schema Discovery** | Database introspection | Connection ID | Tables, columns, relationships |
| **Query Intent** | NL understanding, classification | User query + schema | Intent type, entities |
| **SQL Generation** | NL to SQL conversion | Intent + schema | SQL query |
| **Query Safety** | Security validation (HARD GATE) | SQL query | Approved/Rejected |
| **Query Executor** | Safe query execution | Approved SQL | Results |
| **Result Analyzer** | Data analysis, insights | Results + intent | Summary, insights |
| **Visualization** | Chart recommendations | Results + analysis | Vega-Lite spec |

## Tech Stack

### Backend
- **Framework**: FastAPI
- **Validation**: Pydantic v2
- **Database Access**: SQLAlchemy (async)
- **Authentication**: JWT (python-jose)
- **LLM**: Google Gemini API
- **Visualization**: Vega-Lite JSON specs

### Frontend
- **Framework**: React 18 + TypeScript
- **Styling**: TailwindCSS
- **State**: Zustand
- **Server State**: React Query
- **Charts**: Vega-Lite React

## Project Structure

```
data-agent/
├── backend/
│   ├── app/
│   │   ├── agents/           # All agent implementations
│   │   │   ├── base.py       # Abstract base agent
│   │   │   ├── orchestrator.py
│   │   │   ├── schema_discovery.py
│   │   │   ├── query_intent.py
│   │   │   ├── sql_generation.py
│   │   │   ├── query_safety.py
│   │   │   ├── query_executor.py
│   │   │   ├── result_analyzer.py
│   │   │   └── visualization.py
│   │   ├── contracts/        # Pydantic I/O schemas
│   │   ├── core/             # Infrastructure (DB, logging, security)
│   │   ├── auth/             # Authentication module
│   │   ├── api/              # FastAPI routes
│   │   └── llm/              # Gemini client
│   └── tests/
├── frontend/
│   └── src/
└── README.md
```

## Getting Started

### Prerequisites
- Python 3.11+
- Node.js 18+
- Google Gemini API key

### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env

# Edit .env and add your Gemini API key
# GEMINI_API_KEY=your-key-here

# Run the server
python -m app.main
```

### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/register` | Register new user |
| POST | `/api/auth/login` | Get JWT tokens |
| POST | `/api/auth/refresh` | Refresh access token |
| GET | `/api/auth/me` | Get current user |

### Connections
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/connections` | Add database connection |
| GET | `/api/connections` | List connections |
| DELETE | `/api/connections/{id}` | Remove connection |
| POST | `/api/connections/{id}/test` | Test connection |

### Chat
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/chat` | Send message, get response |
| GET | `/api/chat/sessions` | List chat sessions |
| GET | `/api/chat/sessions/{id}` | Get session history |

## Safety Features

The Query Safety Agent acts as a **hard gate** that blocks:

- ✗ All write operations (INSERT, UPDATE, DELETE)
- ✗ All DDL operations (CREATE, DROP, ALTER, TRUNCATE)
- ✗ Dangerous functions (LOAD_FILE, xp_cmdshell, etc.)
- ✗ Multiple SQL statements
- ✗ SQL injection patterns

It also:
- ✓ Adds LIMIT clauses if missing
- ✓ Warns about full table scans
- ✓ Calculates risk scores

## Supported Databases

- PostgreSQL (via asyncpg)
- MySQL (via aiomysql)
- SQLite (via aiosqlite)
- SQL Server (partial support)

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `GEMINI_API_KEY` | Google Gemini API key | Required |
| `JWT_SECRET_KEY` | JWT signing key | Change in production |
| `ENCRYPTION_KEY` | Credential encryption key | Change in production |
| `DATABASE_URL` | App database URL | SQLite |
| `LOG_LEVEL` | Logging level | INFO |

## Running Tests

```bash
cd backend
pytest tests/ -v
```

## License

MIT

# Project Context

## Purpose
Research Assistant is an AI-powered academic research platform designed to help users manage research workspaces, interact with academic papers, and collaborate with AI for intelligent research assistance. The platform provides features including workspace management, paper reading with AI chat, mindmap generation, ideation tools, and session tracking.

### Core Features
- Workspace-based organization for research projects
- PDF paper upload and management with MindMap generation
- AI-powered chat conversations anchored to specific papers
- Reading session tracking per paper per user
- Ideation system for capturing and organizing research ideas
- Authentication using cookie-based user sessions

## Tech Stack

### Frontend
- **React 18** with TypeScript
- **Vite** - Build tool and development server
- **React Router v6** - Client-side routing
- **TailwindCSS v3.4** - Utility-first CSS framework
- **Radix UI + shadcn/ui** - Headless UI components
- **pnpm** - Package manager with offline preference

### Backend
- **FastAPI 0.109** - Modern Python web framework
- **SQLAlchemy 2.0** - ORM for database operations
- **Pydantic v2** - Data validation and settings management
- **uvicorn** - ASGI server
- **MySQL** - Primary database

### External Services
- **阿里云通义千问 (Qwen)** - LLM for AI chat and mindmap generation
- **Semantic Scholar API** - Academic paper search and metadata
- **MinerU API** - PDF document parsing and processing

## Project Conventions

### Code Style

#### Frontend (TypeScript/React)
- **Component Architecture**: Page-based routing with feature-based organization
- **Naming**: PascalCase for components, camelCase for functions/variables
- **Imports**: Use path alias `@/` mapped to `/src`
- **TypeScript**: Strict mode enabled with ESNext target
- **Styling**: TailwindCSS with custom design system tokens
- **Linting**: ESLint with TypeScript and React hooks rules
  - `'@typescript-eslint/no-unused-vars': 'off'`
  - `'@typescript-eslint/no-explicit-any': 'off'`
- **ESM Only**: `type: "module"` in package.json, no CommonJS

#### Backend (Python)
- **Router Pattern**: Feature-based modules in `/backend/routers/`
- **Naming**: snake_case for functions/variables, PascalCase for classes
- **Imports**: Group by standard library → third-party → local imports
- **Type Hints**: All functions must have type annotations
- **Async/Await**: Use async routes and database operations
- **Configuration**: Pydantic Settings for environment management

### Architecture Patterns

#### Frontend Architecture
- **Page-based Routing**: Each route has a corresponding component in `/src/pages/`
- **API Client**: Centralized API client in `/src/lib/api.ts` with baseURL configuration
- **State Management**: React Context for global state (AuthContext)
- **Component Hierarchy**:
  - Pages (routing targets)
  - Components (reusable UI elements)
  - Contexts (state providers)
  - Hooks (custom reusable logic)
  - Lib (utility libraries)
  - Types (TypeScript definitions)

#### Backend Architecture
- **Router Modules**: Each feature has its own router module
  - `auth_router.py` - Cookie authentication endpoints
  - `workspace_router.py` - Workspace CRUD operations
  - `papers_router.py` - Paper upload and management
  - `mindmap_router.py` - Mindmap generation and management
  - `chat_router.py` - AI chat conversations
  - `idea_router.py` - Ideation features
  - `session_router.py` - Reading session tracking
- **Database Layer**: SQLAlchemy models in `models.py` with relationships
- **Agent System**: Extensible AI agent framework in `/backend/agents/` (currently no active agents)
- **Authentication**: Cookie-based using `userId` cookie, auto-creates users on first access

#### API Design Patterns
- **RESTful endpoints** with clear resource naming
- **Consistent response formats**: `{ "data": {...}, "status": "success" }`
- **Error handling**: HTTP status codes with descriptive error messages
- **Authentication**: Cookie-based, all endpoints require `userId` (except `/health`)

### Testing Strategy
- **No test suite currently exists** (documented but not implemented)
- **Manual testing** via `/docs` Swagger UI for backend endpoints
- **Development mode** uses `DEV_USER_ID` for simplified testing
- API testing with curl commands documented in CLAUDE.md

### Git Workflow
- **Main branch**: `master` (used for PRs)
- **Branch naming**: Feature branches for all work, no direct commits to master
- **Commit style**: Meaningful commit messages (avoid "fix", "update", "changes")
- **Remote**: Origin at `https://github.com/yaoing/research-assistant.git`
- **Status**: Recent commits show migration from Supabase to FastAPI backend

## Domain Context

### Core Entities
- **User**: Identified by `user_id`, auto-created on first cookie access
- **Workspace**: Container for organizing papers and ideas
- **Paper**: Academic paper with PDF upload and metadata
- **MindmapNode**: Hierarchical nodes for paper mindmaps (tree structure)
- **Conversation**: AI chat sessions linked to specific papers
- **Session**: Reading progress tracking per user per paper
- **IdeaCard**: Research ideas and notes within workspaces

### Data Relationships
- User (1) → (N) Workspace
- Workspace (1) → (N) Paper
- Workspace (1) → (N) IdeaCard
- Paper (1) → (N) MindmapNode
- Paper (1) → (N) Conversation
- User (1) → (N) Conversation (per paper)
- User (1) → (N) Session (per paper)

### Development Context
- **Environment separation**: Development mode via `DEV_USER_ID`, production uses real cookies
- **CORS**: Configured for `http://localhost:5173` and `http://localhost:3000`
- **Build modes**: Production builds disable source identifier plugin via `BUILD_MODE=prod`
- **File uploads**: PDF uploads stored in `./uploads` directory (configurable via `UPLOAD_DIR`)
- **API keys**: LLM, Semantic Scholar, and MinerU require API keys in `.env`

## Important Constraints

### Technical Constraints
- **Database**: MySQL with UTF8MB4 character set required
- **File Storage**: Local filesystem for PDF uploads (no cloud storage yet)
- **Authentication**: Cookie-based only (no OAuth, JWT for sessions)
- **Browser Support**: Modern browsers with ES2020+ support
- **Node Version**: Compatible with Vite's requirements

### Business Constraints
- **No production deployment documented**: Development setup only
- **No monitoring or logging infrastructure**: Basic FastAPI logging only
- **No rate limiting**: API endpoints have no rate limiting implemented
- **No backup strategy**: Database backups not automated
- **No analytics or metrics**: No user tracking or usage analytics

### Development Constraints
- **pnpm offline**: Scripts use `--prefer-offline` flag
- **Manual dependency management**: `pnpm clean` removes lock files and node_modules
- **TypeScript strict mode**: All code must pass strict type checking
- **ESM only**: No CommonJS modules allowed

## External Dependencies

### AI/ML Services
- **阿里云通义千问 (Qwen)**: Primary LLM for chat and generation
  - Endpoint: Configured in `backend/.env` as `LLM_API_URL` and `OPENAI_API_KEY`
  - Usage: AI chat responses, mindmap generation
  - Constraints: Requires account with sufficient credits

### Academic APIs
- **Semantic Scholar API**: Academic paper search and metadata
  - Usage: Paper lookup, citation data, author information
  - Authentication: API key required

### Document Processing
- **MinerU API**: PDF parsing and structured extraction
  - Usage: Extract text and structure from uploaded PDFs
  - Configuration: API endpoint and key in `.env`

### UI/UX Libraries
- **Radix UI**: 20+ headless UI components (dialogs, dropdowns, etc.)
- **shadcn/ui**: Styled component system built on Radix
- **ReactFlow**: Interactive node graphs for mindmaps
- **ReactPDF**: PDF rendering in browser
- **Recharts**: Data visualization charts

# WP-01: Project Setup

## Metadata
- **Dependencies:** None
- **Parallelizable With:** WP-02
- **Estimated Complexity:** Low
- **Output:** Project structure, dependencies installed, environment configured

## Objective
Set up the Python project structure with all necessary dependencies and configuration.

## Tasks

### 1. Project Structure
- [x] Create directory structure:
  ```
  src/
  ├── agent/           # Agent orchestration
  ├── tools/           # SpaceX API tools
  ├── api/             # FastAPI endpoints (optional web interface)
  └── cli/             # Console interface
  tests/
  ├── unit/
  └── integration/
  ```
- [x] Create `__init__.py` files in all packages

### 2. Dependencies
- [x] Create `pyproject.toml` with dependencies:
  ```
  openai>=1.0.0
  httpx>=0.25.0
  pydantic>=2.0.0
  python-dotenv>=1.0.0
  rich>=13.0.0        # For console formatting
  ```
- [x] Create `requirements.txt` for pip fallback
- [ ] Install dependencies in virtual environment

### 3. Environment Configuration
- [x] Create `.env.example` with required variables:
  ```
  OPENAI_API_KEY=your-key-here
  SPACEX_API_BASE_URL=https://api.spacexdata.com/v4
  ```
- [x] Create `.env` from example (do NOT commit actual keys)
- [x] Add `.env` to `.gitignore`

### 4. Configuration Module
- [x] Create `src/config.py`:
  ```python
  from pydantic_settings import BaseSettings

  class Settings(BaseSettings):
      openai_api_key: str
      spacex_api_base_url: str = "https://api.spacexdata.com/v4"
      model_name: str = "gpt-4o-mini"

      class Config:
          env_file = ".env"

  settings = Settings()
  ```

### 5. Logging Setup
- [x] Create `src/logging_config.py` with structured logging
- [x] Configure log levels via environment variable

## Acceptance Criteria
- [x] `python -c "from src.config import settings"` runs without error
- [x] All directories exist with `__init__.py` files
- [x] `.env` is in `.gitignore`
- [ ] Dependencies install successfully

## Files to Create
- `pyproject.toml`
- `requirements.txt`
- `.env.example`
- `.gitignore`
- `src/__init__.py`
- `src/config.py`
- `src/logging_config.py`
- `src/agent/__init__.py`
- `src/tools/__init__.py`
- `src/api/__init__.py`
- `src/cli/__init__.py`
- `tests/__init__.py`

# SpaceX Agent - Quick Start Guide

## 5-Minute Setup

### Step 1: Extract and Navigate
```bash
unzip spacex-agent.zip
cd spacex-agent
```

### Step 2: Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### Step 3: Install Dependencies
```bash
pip install -r requirements.txt
```

Expected output:
```
Installing collected packages: openai, httpx, pydantic, rich, tenacity...
Successfully installed...
```

### Step 4: Configure API Key
```bash
cp .env.example .env
```

Edit `.env` file and add your OpenAI API key:
```env
OPENAI_API_KEY=sk-your-actual-key-here
SPACEX_API_BASE_URL=https://api.spacexdata.com/v4
MODEL_NAME=gpt-4o-mini
LOG_LEVEL=INFO
```

Get your OpenAI API key from: https://platform.openai.com/api-keys

### Step 5: Run the Agent
```bash
python -m src.cli.main
```

Expected output:
```
Initializing SpaceX Agent...
Loading rocket data...
Loading launchpad data...

Welcome to SpaceX Agent!
Ask me anything about SpaceX launches and rockets.
Type /help for commands or /exit to quit.

You:
```

## Try These Queries

### Launch Queries
```
You: When was the last SpaceX launch?
```
Agent will query the API and return details about the most recent launch.

```
You: What's the next SpaceX launch?
```
Agent will return upcoming launch information.

```
You: How many launches did SpaceX complete in 2024?
```
Agent will count and return the total for 2024.

### Rocket Queries
```
You: Tell me about the Falcon 9 rocket
```
Agent will return specifications and details.

```
You: Compare Falcon 9 and Falcon Heavy
```
Agent will create a side-by-side comparison table.

### Follow-up Questions
```
You: Tell me about the Falcon 9 rocket
Assistant: [Provides Falcon 9 details]

You: How many stages does it have?
Assistant: [Answers about Falcon 9 stages without needing to repeat context]
```

## Special Commands

While chatting:
- `/help` - Show available commands
- `/history` - View conversation history
- `/clear` - Clear conversation history
- `/exit` or `/quit` - Exit the application

## Troubleshooting

### "OpenAI API key not configured"
**Problem**: The .env file doesn't have a valid API key.

**Solution**:
```bash
# Make sure .env exists
ls -la .env

# Edit it and add your real API key
nano .env  # or your preferred editor
```

### "Module not found" error
**Problem**: Dependencies not installed or wrong Python version.

**Solution**:
```bash
# Check Python version (should be 3.11+)
python --version

# Reinstall dependencies
pip install -r requirements.txt
```

### "Connection timeout" or API errors
**Problem**: Network issues or SpaceX API temporarily unavailable.

**Solution**: The agent has automatic retry logic. Wait a few seconds and try again. If it persists, check your internet connection.

### Virtual environment not activated
**Problem**: Commands fail because venv not activated.

**Solution**:
```bash
# On macOS/Linux
source venv/bin/activate

# On Windows
venv\Scripts\activate

# You should see (venv) in your prompt
```

## Running Tests

### Unit Tests (Fast, No API Key Needed)
```bash
pytest tests/unit -v
```

Expected: All tests pass in <1 second.

### Integration Tests (No OpenAI Key Needed - Uses Mocks)
```bash
pytest tests/integration -m integration -v
```

Expected: All tests pass, showing mocked API interactions.

### Coverage Report
```bash
pytest --cov=src --cov-report=html
```

View coverage: Open `htmlcov/index.html` in your browser.

## Project Structure

```
spacex-agent/
├── src/                    # Source code
│   ├── agent/             # Agent core logic
│   ├── tools/             # SpaceX API tools
│   └── cli/               # Command-line interface
├── tests/                 # Test suite
│   ├── unit/              # Fast, isolated tests
│   └── integration/       # End-to-end tests
├── README.md              # Full documentation
├── requirements.txt       # Python dependencies
└── .env                   # Your API key (not in git)
```

## Common Workflows

### Development Mode
```bash
# 1. Activate environment
source venv/bin/activate

# 2. Run tests
pytest tests/unit -v

# 3. Run agent
python -m src.cli.main

# 4. Make changes to code

# 5. Re-run tests
pytest tests/unit -v
```

### Code Formatting
```bash
# Format code
black src/ tests/

# Check linting
ruff check src/ tests/

# Type checking
mypy src/
```

### Fresh Install Test
```bash
# 1. Deactivate and remove venv
deactivate
rm -rf venv/

# 2. Create new venv
python -m venv venv
source venv/bin/activate

# 3. Install from requirements
pip install -r requirements.txt

# 4. Should work immediately
python -m src.cli.main
```

## Architecture at a Glance

```
User → Chat Interface → Agent Core → Tools → SpaceX API
                           ↓
                      OpenAI GPT-4
```

1. **User** types a question
2. **Chat Interface** captures input
3. **Agent Core** sends to OpenAI with tool schemas
4. **OpenAI** decides which tools to call
5. **Tools** query SpaceX API
6. **OpenAI** generates natural language response
7. **User** sees formatted answer

## Cost Estimation

Using GPT-4o-mini:
- Average query: 500-1500 tokens
- Cost: ~$0.001-0.003 per query
- 100 queries: ~$0.10-0.30

Very affordable for testing and demonstration!

## Next Steps

1. **Read the full README.md** for comprehensive documentation
2. **Try all example queries** from README
3. **Review the code** in `src/agent/core.py` to understand the flow
4. **Run tests** to see how components work
5. **Explore the tools** in `src/tools/` to see SpaceX API integration

## Getting Help

- **README.md**: Full documentation with architecture and design decisions
- **SYSTEM_OVERVIEW.md**: Detailed component breakdown
- **Code comments**: All classes and methods have docstrings
- **Tests**: See `tests/` for usage examples

## Tips

1. **Start with simple queries**: "When was the last launch?"
2. **Try follow-up questions**: Test context retention
3. **Use /history**: See what the agent remembers
4. **Check the logs**: Set `LOG_LEVEL=DEBUG` in .env for detailed logs
5. **Experiment**: The agent handles errors gracefully

## Success Indicators

You know it's working when:
- [x] Agent starts without errors
- [x] Query returns real SpaceX data
- [x] Follow-up questions work
- [x] Tool calls are visible in console
- [x] Responses are well-formatted

## What Makes This Agent Special

1. **Real Data**: Queries live SpaceX API
2. **Smart**: Uses GPT-4o-mini for understanding
3. **Reliable**: Retry logic handles API failures
4. **Fast**: Caching reduces redundant API calls
5. **Beautiful**: Rich console with Markdown rendering
6. **Tested**: Comprehensive test suite
7. **Professional**: Production-ready code quality

---

**You're ready!** Run `python -m src.cli.main` and start asking questions about SpaceX launches and rockets.

Enjoy exploring space data with AI!

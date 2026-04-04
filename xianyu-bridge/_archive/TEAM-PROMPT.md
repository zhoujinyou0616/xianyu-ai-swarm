Read DESIGN.md in the project root carefully. It is the complete specification.

Then set up a development team and implement the full xianyu-bridge-v2 project:

1. First, spawn a researcher agent (model: sonnet) to analyze the old project at D:\gitwork\xianyu-ai-swarm\. Key files to analyze:
   - services/xianyu_gateway/protocol.py (WS connection + mtop client)
   - backend/xianyu/service.py (mtop API)
   - services/xianyu_gateway/manager.py (account management)
   - agents/brain/negotiation.py (negotiation strategies)
   - agents/memory/customer_profile.py (customer profile DB)
   - database.py (SQLAlchemy models)
   
   Researcher should produce a migration guide in .plans/xianyu-bridge-v2/researcher/research-old-code/findings.md
   For each file: core classes, method signatures, init flow, data flow, what to migrate vs what to drop.

2. After researcher completes, spawn a backend-dev agent (model: opus) to implement ALL modules in this order:
   - config.py + db.py
   - llm/provider.py + llm/prompts/*.txt
   - mtop_client.py (migrate from old project)
   - ws_connection.py (migrate from old project)
   - cookie_guard.py
   - pipeline/router.py + pipeline/fast_reply.py
   - pipeline/negotiation.py
   - pipeline/memory.py + pipeline/sender.py
   - pipeline/__init__.py (MessagePipeline class)
   - account_manager.py
   - http_api.py (FastAPI REST API)
   - main.py (process entry point)
   - ecosystem.config.js + README.md

   All source code goes in xianyu_bridge/ directory.
   Follow DESIGN.md exactly for DB schema, API endpoints, pipeline logic.

3. After backend-dev completes Phase 1, spawn a reviewer agent (model: opus) to review:
   - Security (cookie handling, API auth, SQL injection)
   - Code quality (error handling, async patterns)
   - Architecture compliance (matches DESIGN.md)

Planning files are in .plans/xianyu-bridge-v2/.
CLAUDE.md has team operations manual.
Old project reference: D:\gitwork\xianyu-ai-swarm\

Key constraints:
- NO Redis, NO ChromaDB, NO message queue
- SQLite only
- All async (asyncio + aiohttp)
- Python 3.11+
- Keep functions under 50 lines, files under 800 lines

Start with researcher, then backend-dev, then reviewer. Go!
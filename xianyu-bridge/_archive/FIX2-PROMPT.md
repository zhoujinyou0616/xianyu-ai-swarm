Fix all startup integration errors in xianyu-bridge-v2. The project is at D:\gitwork\xianyu-bridge-v2.

Current status: Bridge starts but crashes at AccountManager.__init__() - it's passed db_engine but doesn't accept arguments.

Read these files and fix ALL integration mismatches between them:
1. main.py - the startup orchestrator
2. account_manager.py - AccountManager class
3. pipeline/__init__.py - MessagePipeline class  
4. http_api.py - create_app function
5. cookie_guard.py - CookieGuard class

Run the app after each fix to find the next error. Keep fixing until the server starts successfully on port 13000 and responds to GET /health.

Use venv python: D:\gitwork\xianyu-bridge-v2\venv\Scripts\python.exe
Workdir: D:\gitwork\xianyu-bridge-v2

The .env file is already configured. The bridge should start with no accounts (empty DB is fine).

After successful start, commit all changes.
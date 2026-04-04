Fix all syntax errors in the following files:
1. D:\gitwork\xianyu-bridge-v2\xianyu_bridge\config.py - has syntax errors on string literals and field descriptions
2. D:\gitwork\xianyu-bridge-v2\xianyu_bridge\llm\provider.py - needs to be updated to match new config

 Read both files carefully and then fix all issues.

 After fixing, run: D:\gitwork\xianyu-bridge-v2\venv\Scripts\python.exe -c "from xianyu_bridge.config import Settings; print('config OK:', list(Settings.model_fields.keys())" to verify it imports works. Use venv python: D:\gitwork\xianyu-bridge-v2\venv\Scripts\python.exe and Workdir: D:\gitwork\xianyu-bridge-v2

 The config.py has syntax errors ( broken string literals in Field() descriptions - make sure ALL Field() calls have proper closing quotes and parentheses and and description strings. After fixing config.py, then fix provider.py to support multi-provider. The provider.py should:
 1. Support multiple providers (6 built-in: dashscope, deepseek, zhipu, moonshot, minimax, openai, custom)
  2. Each provider has: api_key, base_url, models (fast+deep), timeout, temperature
 max_tokens
  3. Support hot-swapping providers at runtime via set_active_provider()
  4. Support custom providers via llm_custom_providers JSON env var
  5. Keep generate_fast() and generate_deep() backward-compatible
  6. Add health_check() and list_providers() API endpoints in http_api.py

  7. Mask API keys in logs

 Keep all existing functionality working. The MessagePipeline, etc. use the provider through get_settings().llm

 Commit when done.


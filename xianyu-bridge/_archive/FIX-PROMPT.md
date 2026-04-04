Fix the 5 CRITICAL security vulnerabilities found by the reviewer.

Read the reviewer findings at .plans/xianyu-bridge-v2/reviewer/findings.md for full details.

Here are the 5 CRITICAL issues to fix:

1. CRITICAL-001: Cookies stored as plaintext in database (db.py)
   - Add encryption for cookie storage using cryptography.fernet
   - Add ENCRYPTION_KEY to config.py
   - Encrypt on write, decrypt on read

2. CRITICAL-002: eval() used for JSON parsing (pipeline/memory.py around line 100)
   - Replace eval() with json.loads() or ast.literal_eval()
   - This is a code injection vulnerability

3. CRITICAL-003: Default secret "change-me" allows auth bypass (config.py)
   - Add validator that rejects the default secret value
   - Raise error on startup if secret is not changed

4. CRITICAL-004: Cookie exposure in logs (multiple files)
   - Add a redact_cookie() helper function
   - Use it everywhere cookies are logged
   - Never log raw cookie values

5. CRITICAL-005: SQL injection in LIKE queries (pipeline/memory.py around lines 141-142)
   - Use parameterized queries instead of string formatting
   - Ensure all user input is properly escaped

After fixing, update requirements.txt to add cryptography dependency.
Then commit all changes.
# xianyu-ai-swarm Migration Guide

## Overview
This document provides a comprehensive analysis of the old xianyu-ai-swarm codebase and migration recommendations for the new xianyu-bridge-v2 implementation.

## 1. services/xianyu_gateway/protocol.py Analysis

### Core Classes
1. **GoofishMtopClient**
   - Purpose: H5 API client for Xianyu mtop requests
   - Key methods: `call()`, `fetch_profile()`, `fetch_live_token()`
   - Manages cookie-based authentication and token refresh

2. **GoofishLiveClient**
   - Purpose: WebSocket client for real-time messaging
   - Key methods: `send_message()`, `listen_forever()`, `_heartbeat_loop()`
   - Manages WebSocket connection and message routing

3. **LiveToken** (dataclass)
   - Purpose: Stores access token and device ID for live connections
   - Fields: `access_token`, `device_id`

4. **GatewayProtocolError** (exception class)
   - Purpose: Custom exception for protocol-related errors
   - Includes session expiration handling

### Method Signatures
```python
# GoofishMtopClient
async def call(self, api: str, *, version: str = "1.0", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]
async def fetch_profile(self) -> Dict[str, Any]
async def fetch_live_token(self, device_id: str) -> LiveToken

# GoofishLiveClient
async def send_message(self, *, conversation_id: str, peer_user_id: str, content: str) -> None
async def listen_forever(self) -> None
```

### Initialization Flow
1. Parse raw cookies into cookie map
2. Create aiohttp.ClientSession with proper headers
3. For MTop client: Bootstrap H5 token on first call
4. For Live client: Connect to WebSocket, register, start heartbeat

### Data Flow
```
Raw Cookie → Cookie Map → Session Creation → Token Management → API Calls
                                      ↓
                               WebSocket Connection → Message Handling → Heartbeat
```

### Migration Decision
- **KEEP**:
  - GoofishMtopClient and GoofishLiveClient classes (core protocol)
  - Token management logic
  - WebSocket connection and heartbeat mechanism
  - Utility functions (parse_cookie_map, make_mid, make_uuid)
- **REFACTOR**:
  - Remove dependency on specific constants (GOOFISH_* URLs)
  - Make all URLs configurable
  - Simplify error handling (remove Chinese error messages for international use)
- **DROP**:
  - None (all core functionality is needed)

## 2. backend/xianyu/service.py Analysis

### Core Classes
1. **XianyuMTopClient**
   - Purpose: Main API client for Xianyu operations
   - Key methods: `call()`, `get_sessions()`, `get_messages()`, `get_item_detail()`
   - Handles all mtop API interactions

2. **LoginProfile** (dataclass)
   - Purpose: User profile data structure
   - Fields: `user_id`, `main_user_id`, `display_name`, `display_nick`, `avatar`

3. **XianyuAPIError** (exception class)
   - Purpose: Custom exception for API errors
   - Includes session expiration handling

### Method Signatures
```python
# XianyuMTopClient
async def call(self, api: str, v: str = "1.0", data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]
async def get_login_user_info(self) -> LoginProfile
async def get_sessions(self, fetch_num: int = 10, session_types: Optional[List[int]] = None) -> List[Dict[str, Any]]
async def get_messages(self, session_id: str, fetchs: int = 20, version: Optional[int] = None) -> List[Dict[str, Any]]
async def get_item_detail(self, item_id: str) -> Dict[str, Any]

# Utility functions
async def inspect_binding_cookie(raw_cookie: str, expected_xianyu_id: Optional[str] = None, ...) -> Dict[str, Any]
def ingest_sync_payload_to_local_db(...) -> Dict[str, Any]
async def sync_binding_to_local_db(...) -> Dict[str, Any]
```

### Initialization Flow
1. Extract cookie map from raw cookie
2. Create aiohttp.ClientSession
3. Bootstrap H5 token on first API call
4. Handle session expiration and token refresh

### Data Flow
```
Raw Cookie → Validation → Profile Fetch → Session Sync → Message Sync → Local DB Storage
```

### Migration Decision
- **KEEP**:
  - XianyuMTopClient class (core API functionality)
  - Message extraction and normalization functions
  - Session and message synchronization logic
  - Database ingestion functions
- **REFACTOR**:
  - Split large functions into smaller, focused modules
  - Remove hardcoded constants (MTOB_* values)
  - Simplify message content extraction
  - Make all API endpoints configurable
- **DROP**:
  - `_coerce_datetime` (use built-in datetime handling)
  - Complex message deduplication logic (simplify in new version)

## 3. services/xianyu_gateway/manager.py Analysis

### Core Classes
1. **GatewayAccountState**
   - Purpose: State management for individual Xianyu accounts
   - Fields: `account_id`, `raw_cookie`, `xianyu_id`, `connected`, `live_active`, etc.
   - Manages connection state and live client

2. **XianyuGatewayManager**
   - Purpose: Main manager for multiple Xianyu accounts
   - Key methods: `connect_account()`, `start_live()`, `stop_live()`, `send_message()`
   - Handles account lifecycle and message routing

### Method Signatures
```python
# XianyuGatewayManager
async def connect_account(self, *, account_id: str, raw_cookie: str, xianyu_id: Optional[str], nickname: Optional[str], auto_start_live: bool) -> Dict[str, Any]
async def start_live(self, account_id: str) -> Dict[str, Any]
async def stop_live(self, account_id: str) -> Dict[str, Any]
async def send_message(self, *, account_id: str, conversation_id: str, peer_user_id: str, content: str) -> Dict[str, Any]
async def sync_recent(self, account_id: str, *, fetch_sessions: int, messages_per_session: int) -> Dict[str, Any]
```

### Initialization Flow
1. Create account state with validation
2. Store in manager's states dictionary
3. Optionally start live connection
4. Manage WebSocket lifecycle

### Data Flow
```
Account Connection → State Creation → Validation → (Optional) Live Start → Message Handling → State Updates
```

### Migration Decision
- **KEEP**:
  - GatewayAccountState and XianyuGatewayManager classes
  - Account connection and state management
  - Live loop and polling mechanism
  - Message routing logic
- **REFACTOR**:
  - Remove dependency on FastAPI exceptions (use standard HTTP exceptions)
  - Simplify state management (reduce nested async operations)
  - Make sync intervals configurable
- **DROP**:
  - Global `_manager` singleton pattern (use dependency injection)

## 4. agents/brain/negotiation.py Analysis

### Core Classes
1. **NegotiationAgent**
   - Purpose: Handles price negotiation strategies
   - Key methods: `negotiate()`, `calculate_counter_offer()`, `generate_negotiation_reply()`
   - Manages customer type classification and pricing strategies

### Method Signatures
```python
# NegotiationAgent
async def negotiate(self, params: Dict[str, Any]) -> Dict[str, Any]
async def classify_customer(self, customer_id: str, params: Dict[str, Any]) -> str
async def calculate_counter_offer(self, base_price: float, cost: float, offer_price: float, strategy: Dict[str, Any], round_num: int) -> float
async def generate_negotiation_reply(self, counter_offer: float, customer_type: str, round_num: int) -> str
```

### Initialization Flow
1. Initialize strategies configuration
2. Set up database connection
3. Initialize negotiation history tracking

### Data Flow
```
Customer Message → Customer Classification → Strategy Selection → Price Calculation → Reply Generation → Action Execution
```

### Migration Decision
- **KEEP**:
  - STRATEGIES configuration (core pricing logic)
  - Customer classification logic
  - Price calculation algorithm
  - Reply generation patterns
- **REFACTOR**:
  - Remove dependency on BaseAgent (implement as standalone service)
  - Make strategies configurable via database
  - Add more sophisticated customer classification
  - Support multiple negotiation strategies
- **DROP**:
  - Message bus integration (use direct service calls)
  - Simple history tracking (use database storage)

## 5. agents/memory/customer_profile.py Analysis

### Core Classes
1. **CustomerProfileAgent**
   - Purpose: Manages customer profiles and behavior tracking
   - Key methods: `handle_message()`, `get_profile()`, `update_profile()`
   - Calculates CLV scores and risk assessment

### Method Signatures
```python
# CustomerProfileAgent
async def handle_message(self, message_data: Dict[str, Any]) -> Dict[str, Any]
async def get_profile(self, params: Dict[str, Any]) -> Dict[str, Any]
async def update_profile(self, params: Dict[str, Any]) -> Dict[str, Any]
def _calculate_clv(self, behavior: Dict[str, Any]) -> float
def _assess_risk(self, behavior: Dict[str, Any]) -> str
```

### Initialization Flow
1. Set up database connection
2. Initialize vector database (ChromaDB)
3. Start profile tracking

### Data Flow
```
Message Received → Profile Fetch/Creation → Behavior Update → CLV Calculation → Risk Assessment → Profile Storage
```

### Migration Decision
- **KEEP**:
  - Customer profile data structure
  - Behavior tracking logic
  - CLV calculation algorithm
  - Risk assessment rules
- **REFACTOR**:
  - Remove ChromaDB dependency (use SQLite vector extensions or external service)
  - Make profile fields configurable
  - Add more sophisticated behavior analysis
  - Support profile versioning
- **DROP**:
  - Vector database integration (simplify to regular database storage)
  - Message bus publishing (use direct service calls)

## 6. database.py Analysis

### Core Classes
1. **Customer**
   - Purpose: Customer data storage
   - Fields: `id`, `xianyu_id`, `name`, `region`, `age_range`, `spending_power`, `purchase_history`, `behavior`, `preferences`, `clv_score`, `risk_level`

2. **Product**
   - Purpose: Product data storage
   - Fields: `id`, `xianyu_id`, `title`, `description`, `category`, `price`, `cost`, `stock`, `status`

3. **Message**
   - Purpose: Message data storage
   - Fields: `id`, `chat_id`, `customer_id`, `direction`, `content`, `intent`, `sentiment`

4. **Transaction**
   - Purpose: Transaction history storage
   - Fields: `id`, `customer_id`, `product_id`, `transaction_type`, `amount`, `status`, `ai_decision`, `outcome`

5. **ConversationAutomationState**
   - Purpose: Track conversation automation state
   - Fields: `conversation_id`, `latest_customer_message_id`, `ai_paused_until`, `status`, `state_meta`

6. **DecisionLog**
   - Purpose: AI decision logging
   - Fields: `id`, `agent_name`, `context`, `decision`, `reasoning`, `outcome`, `confidence`

7. **Account**
   - Purpose: Xianyu account storage
   - Fields: `id`, `xianyu_id`, `nickname`, `cookie`, `health_score`, `status`

8. **User**
   - Purpose: Application user storage
   - Fields: `id`, `username`, `password_hash`, `role`, `permissions`

9. **BrowserAgentDevice** / **BrowserAgentTask**
   - Purpose: Browser automation support
   - Fields for device pairing, task management

10. **MarketingCampaign**
    - Purpose: Marketing campaign storage
    - Fields: `id`, `type`, `title`, `content`, `target_audience`, `schedule_time`, `status`

### Migration Decision
- **KEEP**:
  - Customer, Product, Message tables (core functionality)
  - Transaction table (for history tracking)
  - Account table (for Xianyu account management)
  - User table (for application users)
- **REFACTOR**:
  - Remove unused tables (BrowserAgent*, ProductKnowledge, MarketingCampaign)
  - Simplify ConversationAutomationState (reduce complexity)
  - Add proper indexes for performance
  - Use UUID for primary keys
- **DROP**:
  - BrowserAgent tables (not needed in v2)
  - ProductKnowledge (vector search not needed initially)
  - MarketingCampaign (not in scope for v2)

## Key Migration Considerations

### Technology Stack Changes
1. **Database**:
   - Keep SQLite but remove complex configurations
   - Add proper indexing strategy
   - Use connection pooling

2. **Async/Await**:
   - All code should be async
   - Use modern async patterns
   - Avoid sync database operations

3. **Dependencies**:
   - Remove ChromaDB dependency
   - Remove complex message bus system
   - Keep aiohttp, SQLAlchemy, loguru

4. **Architecture**:
   - Remove agent-based architecture
   - Use service-oriented design
   - Implement proper dependency injection

### Code Quality Improvements
1. **Function Size**: Break down large functions (>50 lines)
2. **File Size**: Keep files under 800 lines
3. **Error Handling**: Simplify exception handling
4. **Configuration**: Make all constants configurable
5. **Testing**: Add comprehensive test coverage

### Security Considerations
1. **Cookie Storage**: Secure storage and encryption
2. **Session Management**: Proper session timeout
3. **Input Validation**: Validate all API inputs
4. **Rate Limiting**: Implement API rate limits

## Migration Strategy

### Phase 1: Core Protocol (High Priority)
1. Migrate `protocol.py` with simplified error handling
2. Update URLs to be configurable
3. Test with actual Xianyu API

### Phase 2: Service Layer (High Priority)
1. Migrate `service.py` core functionality
2. Simplify message extraction logic
3. Implement proper database integration

### Phase 3: Account Management (Medium Priority)
1. Migrate `manager.py` state management
2. Remove singleton pattern
3. Add proper dependency injection

### Phase 4: Business Logic (Low Priority)
1. Implement simplified negotiation strategies
2. Create customer profile service
3. Add basic analytics and reporting

### Phase 5: Cleanup and Optimization
1. Remove unused dependencies
2. Optimize database queries
3. Add comprehensive logging
4. Implement monitoring and metrics
# RS256 Migration for ChatGPT MCP OAuth Integration

## What Changed

### **Summary:**
Migrated JWT access tokens from **HS256 (symmetric)** to **RS256 (asymmetric)** signing to support ChatGPT MCP OAuth requirements.

---

## Changes Made

### **1. Token Signing Algorithm**
**File:** `app/utils/auth.py`

**Changed:**
- Algorithm: `HS256` → `RS256`
- Signing key: `SECRET_KEY` (shared secret) → `PRIVATE_KEY` (RSA private key)
- Validation: Uses `PUBLIC_KEY` for verification

**Added:**
- RSA key pair generation at startup (2048-bit keys)
- OAuth claims to access tokens: `iss`, `aud`, `scope`

**Note:** Refresh tokens still use HS256 (internal only)

---

### **2. JWKS Endpoint**
**File:** `app/routes/oauth.py` (NEW)

**Added:**
- `GET /.well-known/jwks.json` - Exposes RSA public key in JWK format
- Public key conversion to JWK (JSON Web Key) format
- Required by ChatGPT to validate RS256 token signatures

---

### **3. OAuth Configuration**
**Files:** `environments/environments.py`, `environments/config.py`

**Added per environment:**
- `OAUTH_ISSUER` - Token issuer claim (this backend's URL)
- `OAUTH_AUDIENCE` - Token audience claim (MCP server endpoint)

**Values:**
- **local**: `http://localhost:8000` / `http://localhost:8000/mcp`
- **dev**: `https://dev-mcp-subscription-backend...` / `https://dev-cn-mcp.../mcp`
- **staging**: `https://staging-mcp-subscription-backend...` / `https://staging-cn-mcp.../mcp`
- **production**: `https://mcp-subscription-backend...` / `https://cn-mcp.../mcp`

---

### **4. Router Integration**
**File:** `app/main.py`

**Added:**
- Included `oauth` router for JWKS endpoint

---

## Token Format Changes

### **Before (HS256):**
```json
{
  "sub": "123",
  "exp": 1730745600
}
```

### **After (RS256):**
```json
{
  "sub": "123",
  "exp": 1730745600,
  "iss": "https://dev-mcp-subscription-backend.cuddlynest.com",
  "aud": "https://dev-cn-mcp.cuddlynest.com/mcp",
  "scope": "mcp.access"
}
```

---

## Backward Compatibility

### **✅ Compatible:**
- Token payload structure unchanged (only added claims)
- Existing clients still work
- Same expiration times
- Same endpoints

### **⚠️ Breaking Change:**
- Tokens signed with RS256 (not HS256)
- Clients validating tokens must:
  - Fetch public key from `/.well-known/jwks.json`
  - Verify using RS256 algorithm (not HS256)

**Impact:** cn_mcp QuotaMiddleware needs to handle RS256 validation (already implemented)

---

## Security Improvements

### **HS256 (Old):**
❌ Symmetric key - same secret signs and validates
❌ If secret leaks, anyone can forge tokens
❌ Can't share validation capability without sharing secret

### **RS256 (New):**
✅ Asymmetric keys - private signs, public validates
✅ Public key can be shared safely
✅ Only we can create tokens (private key secret)
✅ Anyone can validate tokens (public key in JWKS)
✅ Industry standard for OAuth/OIDC

---

## Production Notes

### **Key Storage (TODO):**
Currently keys are generated at startup (in-memory). For production:

**Option 1: Environment Variables**
```env
RSA_PRIVATE_KEY=-----BEGIN RSA PRIVATE KEY-----\nMII...
RSA_PUBLIC_KEY=-----BEGIN PUBLIC KEY-----\nMII...
```

**Option 2: AWS Parameter Store**
```python
# Load from Parameter Store instead of generating
PRIVATE_KEY = load_private_key_from_parameter_store()
PUBLIC_KEY = load_public_key_from_parameter_store()
```

**Option 3: AWS Secrets Manager**
- Store keys as SecureString
- Rotate keys periodically
- Update JWKS with new `kid` on rotation

**Recommendation:** Use Parameter Store for now, Secrets Manager for production key rotation.

---

## Testing

### **1. Verify Token Format:**
```bash
# Get token
curl -X POST https://dev-mcp-subscription-backend.cuddlynest.com/users/signin \
  -H "Content-Type: application/json" \
  -d '{"email": "test@example.com", "password": "test123"}'

# Decode at jwt.io and verify:
# - Header: "alg": "RS256"
# - Payload has: iss, aud, scope claims
```

### **2. Verify JWKS Endpoint:**
```bash
curl https://dev-mcp-subscription-backend.cuddlynest.com/.well-known/jwks.json

# Should return:
# {
#   "keys": [{
#     "kty": "RSA",
#     "use": "sig",
#     "kid": "...",
#     "alg": "RS256",
#     "n": "...",
#     "e": "AQAB"
#   }]
# }
```

### **3. Verify Token Validation:**
```bash
# Use token with cn_mcp endpoints
curl https://dev-cn-mcp.cuddlynest.com/properties/country/Greece \
  -H "Authorization: Bearer <RS256_TOKEN>"

# Should work ✅
```

---

## Rollout Plan

### **Phase 1: Deploy to Dev**
1. Deploy subscription backend with RS256
2. Deploy cn_mcp with OAuth
3. Test with ChatGPT Developer Mode

### **Phase 2: Test All Integrations**
1. Test existing API users (Postman, etc.)
2. Test Claude Desktop
3. Test ChatGPT OAuth flow
4. Verify quota/metering still works

### **Phase 3: Deploy to Staging/Production**
1. Update Parameter Store with OAuth configs
2. Deploy backend
3. Deploy cn_mcp
4. Monitor for issues

---

## Files Changed

**Modified:**
- `app/utils/auth.py` - RS256 signing, OAuth claims
- `app/main.py` - Added OAuth router
- `environments/environments.py` - OAuth config per environment
- `environments/config.py` - OAuth settings schema

**Created:**
- `app/routes/oauth.py` - JWKS endpoint
- `RS256_MIGRATION.md` - This documentation

---

## Dependencies

Already installed via `python-jose[cryptography]==3.3.0`:
- ✅ `cryptography` library
- ✅ RSA key support
- ✅ RS256 algorithm

No additional packages needed.

---

## Support

If you encounter issues:
1. Check JWKS endpoint returns valid JWK
2. Verify token has all required claims (iss, aud, scope)
3. Check cn_mcp can fetch JWKS from backend
4. Verify RS256 signature validation works

For questions, contact the cn_mcp team.


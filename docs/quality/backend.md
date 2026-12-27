# Backend
- Measure representative queries for N+1 and inspect query plans before indexing. Bound or paginate large results. Justify caching (including Redis) with hit rate, isolation and invalidation.
- Keep secrets server-side. For local password storage use a maintained password hashing library (prefer Argon2id). Parameterize SQL and test access denials, including role boundaries when using RBAC.
- Check rate limits and session cookie flags (Secure, HttpOnly, appropriate SameSite) where applicable.
- Test integrations with realistic errors, deadlines, duplicate submissions and safe retries. Use idempotency keys for repeatable writes at risk of duplication.

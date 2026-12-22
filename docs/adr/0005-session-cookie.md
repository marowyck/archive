# 5. Session cookie instead of tokens in the browser

**Status:** accepted

Signing in sets an HttpOnly, SameSite cookie with a random value. The database keeps its hash.
Writes also need a CSRF token.

**Why.** Scripts cannot read the cookie, and a session can be ended on the server at any time.

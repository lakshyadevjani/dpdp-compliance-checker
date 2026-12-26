# Security and deployment boundaries

This is a single-operator academic prototype. Docker Compose binds ports to loopback and enables local demo sessions.
Never expose local mode, including via tunnels. For a future deployment configure production mode, a unique admin username
and scrypt password hash, explicit HTTPS origins, HTTPS termination, a request-body limit at the reverse proxy, outbound network
egress controls and a report-retention policy. Sessions are single-process and expire after four hours; do not deploy multiple
workers without a shared session store.

URL retrieval validates DNS A/AAAA results, pins a vetted public IP while retaining TLS hostname verification, validates
each redirect, rejects nonstandard ports, bounds responses, and rejects private/special-use destinations. Network-level
egress filtering is still recommended; DNS and socket timeouts are not a full distributed DoS defence.
TXT/PDF extraction has size, page and text limits; PDF parsing must be isolated before accepting anonymous untrusted uploads.
Generated reports are unique and accessible only after operator login. No source databases, prior reports or historical
environment files have been copied.

Automated scoring is a limited text-matching heuristic, not a legal certification or evidence of implemented controls.
Report potential issues privately to the repository owner; never submit secrets or private policies in GitHub issues.

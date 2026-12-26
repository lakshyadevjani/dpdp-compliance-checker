# Security and deployment boundaries

Single-operator academic prototype, not production-grade privacy compliance software. Do not upload private or confidential policies; use synthetic or publicly accessible text. Reports contain excerpts and summaries. Maximum 100 reports; reports older than 24 hours are pruned on subsequent history/report/analysis access. Authenticated Clear stored reports removes summaries and artifacts. Ephemeral hosted storage may reset at any time.

Local Docker ports bind loopback. Never expose local demo mode, including via tunnels. Hosted mode requires one operator, exact HTTPS origin, username and a unique scrypt hash. Generate the hash locally with Python (never send or commit the plaintext password or store credentials in Git):
```sh
python -c "import getpass,secrets,hashlib; p=getpass.getpass('New DPDP password: '); s=secrets.token_hex(16); print(s+':'+hashlib.scrypt(p.encode(),salt=s.encode(),n=16384,r=8,p=1,dklen=64).hex())"
```
Use a unique strong password. Enter the hash in the deployment provider's environment secret setting. Use HTTPS termination, one worker, an ingress request-body limit, restricted outbound egress and an explicit data retention policy. Cookies are HttpOnly, Secure in production and SameSite Strict. Sessions expire after four hours and are single-process.

URL retrieval is disabled by default in hosted mode. Local mode validates public destinations and every redirect, DNS pins IPs and preserves TLS hostname checks; only enable hosted URL scanning with vetted network-level egress restrictions. DNS/socket timeouts are not a complete DoS defence. Uploads are bounded, PDF parsing is not sandboxed, and authenticated operators should only upload safe sample documents. Production rejects anonymous scans before file parsing; one analysis runs at a time.

Model weights are downloaded from a pinned upstream revision and the ONNX checksum is verified. Inference is local and does not send policy text to a model provider. Semantic matches cannot determine compliance or the truth of a policy; always manually review applicability and actual controls.

No source databases, prior reports or historical env files were copied. Report potential issues privately to the repository owner; never submit secrets or private policies to public GitHub issues.

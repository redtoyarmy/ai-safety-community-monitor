# Proposed architecture and trust boundaries

1. Owner locally invokes bounded refresh; no network calls before Reddit's explicit approval.
2. Proposed future OAuth module (not implemented) would read permitted public data only.
3. Local filtering module processes a small set of permitted items and returns original post permalinks.
4. Any working copy of Reddit content will be ephemeral, with deletion handling as required by Reddit's rules.
5. External ChatGPT/MCP connection is a separate optional design, disabled unless Reddit explicitly authorizes transmitting Reddit-derived content to the third party.

Security controls proposed: secret-store credentials; least-privilege scopes; descriptive User-Agent; backoff and request quotas; no admin tools; content-origin data treated as untrusted; no transmission of secrets; no collection of private/user-specific information.

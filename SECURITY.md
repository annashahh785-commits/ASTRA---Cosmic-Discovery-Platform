# Security Policy

## Reporting a vulnerability

Do not publish exploitable details, credentials, access tokens, personal data, or proof-of-concept attacks in a public issue.

Use GitHub private vulnerability reporting for this repository when enabled. If private reporting is unavailable, contact the repository owner privately through GitHub before disclosing technical details publicly.

Include the affected component, impact, reproduction conditions, a minimal safe reproduction, and any suggested mitigation.

## Secret handling

Never commit secrets. If a credential is exposed:

1. Revoke or rotate it immediately at the issuing provider.
2. Remove it from active deployment configuration.
3. Review repository history and deployment logs for further exposure.
4. Report the incident privately.

Removing a secret from the latest commit does not make a previously exposed credential safe.


## Security controls in the hardening branch

- API request bodies are capped at 16 KiB; chat question length is capped by the request schema.
- Public chat and discovery errors are generic and do not include upstream exception messages.
- Browser security headers include CSP, HSTS, frame protection, MIME sniffing protection, and a restrictive permissions policy.
- CORS uses an explicit allowlist and does not enable credentialed cross-origin requests. Production should remain same-origin unless a reviewed origin is intentionally configured.
- Edge rate limits and managed firewall rules must be verified in Vercel before this branch is promoted.

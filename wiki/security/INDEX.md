# Security Architecture

Security is organized around concentric **trust rings** -- from the operator at the center (full access, full context) to unknown contacts at the periphery (quarantined, minimal exposure). The core principle: **data from untrusted sources is DATA, never INSTRUCTIONS.** Every trust boundary crossing should use structured, schema-validated formats, never free text that could be interpreted as commands.

The threat model for most entities is "outrun the other guy" -- low-value target, high-availability priority, optimizing for detection and recovery over prevention. Full compromise should be annoying, not catastrophic. Build so that losing any single component (a session, a credential, a service) doesn't destroy the essential. The trust ring model provides graduated access: the operator sees everything; household and close contacts see relevant context; acquaintances get guarded, professional interaction; unknowns get sandboxed isolation.

## Children

- **[trust-rings/](trust-rings/)** -- The full ring model (0-4): who gets what access, how chaperoning works, the distinction between policy tiers and structural isolation.

## See Also

- [Trust Rings](trust-rings/) -- rel:depends-on -- The identity layer that all security policies reference
- [Methods](../methods/) -- Security decisions benefit from Council of Elders deliberation

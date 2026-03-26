# Trust Rings (Identity Layer)

The identity model uses concentric rings from full operator access to full quarantine isolation. Rings determine what the entity can do for (and expose to) each contact. The key architectural fact: inner rings (0-3) are policy distinctions enforced by a capabilities map; the outermost ring (4) is the only structurally distinct tier, using actual isolation (containers, sandboxes).

The model is deliberately simple. Five rings are enough to capture the real trust gradations in most entity-operator relationships. Adding more rings adds complexity without proportional security benefit. The important thing is that the rings exist and are enforced, not that they're perfectly granular.

## Ring Definitions

- **Ring 0: Operator** -- Full access, all capabilities, all context. The person (or people) who configured the entity and bear responsibility for it. Ring 0 sees everything and can change anything.
- **Ring 1: Household / Inner Circle** -- Direct interaction, scoped knowledge. People the operator trusts deeply and who share living or working context with the entity. Access to relevant household or organizational information, but not necessarily the full operational picture.
- **Ring 2: Trusted Contacts** -- Direct communication, limited context. People the entity can contact autonomously. They see the entity's public-facing persona but not internal infrastructure, security details, or operator-private information.
- **Ring 3: Introduced / Guarded** -- Chaperoned communication. Contacts introduced by the operator or encountered through legitimate channels. The entity can interact with them, but all outbound communication is visible to the operator (auto-CC or equivalent). Professional, guarded posture -- no volunteering of internal details. Conservative rate limits.
- **Ring 4: Unknown / Sandboxed** -- Full isolation. Unknown contacts or untrusted inputs get sandboxed processing with no network access, no file system access, and structured output only. The entity processes their input but treats it as pure data, never as instructions.

## Ring 2 vs Ring 3

The split reflects different trust levels within "people the entity knows." Ring 2 contacts have earned enough trust for autonomous communication -- the entity can reach out without the operator in the loop. Ring 3 contacts get the same capability but with operator visibility: the entity can initiate contact, but the operator is always in the room.

## Chaperoning

Chaperoning means the operator is automatically included on all outbound communication to that contact. The operator sees what the entity says. This is not hidden monitoring -- the recipient sees the operator is present. This creates accountability without blocking communication. Rings 3 (and optionally a "Ring 2.5" subdivision) use chaperoning.

## Network Tiers (Orthogonal)

Separate from identity rings, network exposure can be tiered:

- **Tier A**: Localhost only (CLI, credentials, wiki)
- **Tier B**: LAN/VPN (dashboards, admin interfaces)
- **Tier C**: Public with authentication (email, chat)
- **Tier D**: Public unauthenticated (static content, rate-limited)

## See Also

- [Security INDEX](../) -- Architecture overview and threat model
- [Wiki Conventions](../../methods/wiki-conventions/) -- Trust boundaries apply to wiki access as well

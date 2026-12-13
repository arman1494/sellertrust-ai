# Security reporting

This repository is a local demonstration with fictional data. Do not connect real seller records or production systems. Review the [trust boundaries](docs/SECURITY_MODEL.md) before enabling a model or registering a peer.

Report suspected issues privately to the repository maintainer through private vulnerability reporting if available. Include a minimal fictional reproduction, platform and dependency versions, the expected denial and actual result. Remove credentials, tokens, local paths and original customer material. No dedicated security contact or response deadline is advertised.

For a suspected leak, stop the application and stdio client, rotate affected provider credentials, reprovision the local client secret and review registrations and sanitized audit events.

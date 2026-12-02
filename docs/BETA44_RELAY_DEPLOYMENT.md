<!-- MBOX-BETA52-DOCS -->
> **Historical material, not 1.0.0-beta.5.2 deployment guidance.** Original text, version references, commands and test evidence are preserved. Any “current” statements below refer to the period described there. For 1.0.0-beta.5.2 use [status](BETA52_STATUS.md) and [documentation](README.md). The private APK still identifies as 1.0.0-beta.5.1.

> **1.0.0-beta.5.1 — current context.** The material below is retained as a historical reference, not current compatibility guidance or acceptance evidence. Use [status](BETA51_STATUS.md), [architecture](ARCHITECTURE.md) and [server setup](SERVER_QUICKSTART.md). MBD2 and explicit egress are mandatory; old formats are unsupported. FastCGI HTTP 500 remain unresolved; optional rotation is disabled on the test deployment. Physical leak testing and independent security review are incomplete.

# beta.4.4: managed relay updates

`bash install.sh --relay-only` builds and tests the current relay, checks the config ABI, backs up the local CLI and relay, and installs them at their standard paths. It does not restart origin/QUIC or upload to REG.RU.

Once: `mboxctl relay configure --ssh USER@HOST --remote-dir /path/to/site --remote-private-dir /path/to/private`. Settings are stored in `/etc/mbox/relay-deploy.json` (0600; no passwords). `mboxctl relay deploy --dry-run`, then `mboxctl relay deploy` use the installed relay and active server.json. Explicit staging overrides remain available. `mboxctl relay status` compares the local and remote SHA-256 and reports the latest backup. After SSH disconnect inspect status before repeating deployment. Existing health checks and rollback remain. No intentional change to origin keys, limits, routing or DNS; deploy transfers the existing HMAC and generated config as before. If local installation is interrupted between replacements, restore the files from LOCAL_BACKUP. Real shared-host acceptance remains required.

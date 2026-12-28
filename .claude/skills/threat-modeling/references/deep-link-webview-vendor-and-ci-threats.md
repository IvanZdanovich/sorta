# Deep link, WebView, vendor, and CI threats

CI_PIPELINE_AND_SECRETS_ARE_TRUST_BOUNDARY — Pull requests cross it.
Wrong: your diagram stops at the running service. It misses the path to production.
Check: the diagram shows the pipeline.
Why: the 2025 Nx compromise stole a publish token through a `pull_request_target` workflow added five days earlier.

VENDOR_CAN_BE_BREACHED_ITS_DATA_LISTED — Do it for each vendor SDK and API.
Wrong: treat the vendor as trusted. Its copy of your customer data is a store you do not control.
Check: each vendor has a list of the data it receives.
Why: the 2026 DBIR counts third parties in 48% of breaches, against 30% a year earlier.

OAUTH_RETURN_BY_VERIFIED_HTTPS_LINK_OR_PKCE — Host the domain file; a custom scheme always needs PKCE, as RFC 8252 says.
Wrong: use a private-use scheme. Several apps can register it, so another app can receive the code.
Check: every OAuth redirect uses a verified https link or sends a PKCE challenge.

DEEP_LINK_PAYMENT_OR_CHANGE_CONFIRMED_BY_USER — Validate every link parameter too.
Wrong: act on a link without asking. Any web page or app can start the action with a link such as myapp://pay?to=...&amt=....
Check: a link alone changes nothing.
Why: this is practitioner consensus with no published measurement.

WEBVIEW_BRIDGE_ONLY_ON_OWN_PAGES_RETURNS_NO_TOKEN — Move token work to native code.
Wrong: expose a bridge broadly. Every page the WebView loads can use it, including pages reached through links.
Check: no bridge method returns a token.
Why: this is practitioner consensus with no published measurement; OWASP MASVS has a platform-interaction group for it.

ANALYTICS_AND_REPLAY_SDK_DATA_LISTED_CARDS_MASKED — Mask password and card fields in recordings.
Wrong: send an advertising id with a hashed email. You create that link.
Check: each SDK has a list of what it receives.
Why: LINDDUN calls it linkability when data links one person across apps.

PERSONAL_DATA_STORE_HAS_RETENTION_AND_DELETION — Build a deletion job for each store.
Wrong: keep chat logs with names and account numbers forever. They are a leak waiting for a breach.
Check: each store names its limit and its path.

# Asterisk PIN bot on heissa (dus.net call-in)

Asterisk 22 built from source on heissa (Debian 13, `build.sh`, run under `systemd-run -p MemoryMax=1500M`).
The dus.net trunk registers from heissa; credentials live only in `/etc/asterisk/pjsip_secret.conf`
(`DUSNET_ACCOUNT` is a placeholder here).

A whitelisted caller (`call_login_whitelist`) hears in German its username and a fresh 4-digit PIN
(10 minutes, single use, void after 3 wrong entries) and logs in on the hv login page with user + PIN.
The client IP is only logged, never used for authentication.

- `hv_pin_bot.py` (AGI) -> `public/call_grant.php` over the VPN (10.8.0.23, key `data/call_grant.key`
  = `/etc/asterisk/hv_call.key` on heissa)
- `make_prompts.sh` creates the German prompts (`sounds/hvpin/*.sln16`) with Piper (thorsten) on the dell
- other callers: DID ending 2835 -> echo test, otherwise "not enabled"
- fail2ban: `asterisk.jail` -> `/etc/fail2ban/jail.d/asterisk.local`

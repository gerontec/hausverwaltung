# Asterisk PIN bot (dus.net call-in)

**Runs on the dell since 2026-12-09 afternoon** (Debian Asterisk 22.5, next to hv). It was first
built on heissa (`build.sh`, `asterisk.service`, `pjsip.conf`, `extensions.conf`: kept for reference,
Asterisk there is disabled): heissa is an IONOS **US** host, 165 ms RTT and 2 % loss to dus.net
-> wobbling audio. dell -> dus.net: 19 ms, 0 % loss; ipgate1 (Strato DE) would be 5.8 ms.

On the dell: `dell_pjsip_patch.py` enables `dusnet-reg` (expiry 120 s keeps the Fritzbox IPv6 pinhole
open) and points `dusnet-trunk` to context `hv-dusnet` (`extensions_hvpin.conf`, included from
extensions.conf); the translator context `from-dusnet` is left untouched. Codec G.722 preferred.

A whitelisted caller (`call_login_whitelist`) hears a ring tone (~3 s, PIN fetched meanwhile), then in
German its username and a fresh 4-digit PIN (10 minutes, single use, void after 3 wrong entries) and
logs in on the hv login page with user + PIN. The client IP is only logged.
Unknown callers may speak name + e-mail after the beep: `hv_access_upload.sh` -> `call_access_request`,
`tools/process_call_requests.py` (cron) transcribes and mails the admin; approve on `?p=callaccess`.

- `hv_pin_bot.py` (AGI, fetch/speak) -> `public/call_grant.php` on 127.0.0.1 (key `data/call_grant.key`
  = `/etc/asterisk/hv_call.key`)
- Door: users listed in `/etc/asterisk/hv_door.conf` (`hv_door.conf.example`) hear "Wähle Neun, um <door>
  zu öffnen" and open it with key 9 (any time, or 5 s after the PIN): Ebyte Modbus-TCP relay, pulse
  mode 1 s, coil 0, every write read back; log `/var/log/asterisk/hv_door.log`. Prompts:
  `DOOR_NAME="..." ONLY="doorhint dooropen doorfail" ./make_prompts.sh`
- Direct SIP: per-user accounts in `/etc/asterisk/pjsip_hvsip.conf` (`pjsip_hvsip.conf.example`,
  `#include` at the end of pjsip.conf), context `hv-sip` sets the caller number from the account
  (`set_var HVPHONE`, never the From header) and jumps into the same bot: PIN + key 9.
  Numbers 0..., +..., 110, 112 go out via the Fritzbox (`fb-out`), log `/var/log/asterisk/hv_sip_out.log`. dus.net keeps
  working unchanged via `dusnet-trunk`.
- `make_prompts.sh` creates the German prompts (`sounds/hvpin/*.sln16`) with Piper thorsten-high
- Call guard (`hv_call_guard.py`, first step of `[dusnet-in]`): every call is logged to
  `/var/log/asterisk/hv_calls.log` (ACCEPT/ANON/BLOCKED/BUSY, number, CLIR flag, SIP source IP); CLIR or no
  usable number -> rejected at once; a NOT whitelisted number's 3rd call within 30 min still passes, then it is
  rejected for 30 min (state `/var/lib/asterisk/hv_call_guard.json`). Whitelisted numbers (asked from hv with
  `call_grant.php` action=check, no PIN issued, cached 5 min) are never blocked; from their 2nd call within
  30 min a female voice (Piper en_US-amy, prompts `cc2`..`cc30`, `ccmany`) says "Call count now <n>." before the PIN. At most 3 calls in the bot at once (group `hvbot`).
  fail2ban cannot do this: all dus.net calls come from the same (ignored) dus.net address.
- fail2ban: jail `asterisk` (`asterisk.jail`; on the dell with LAN/own prefix/dus.net ignored)

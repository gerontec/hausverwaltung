"""Switch the dus.net trunk in the dell's /etc/asterisk/pjsip.conf to the hv PIN bot (09.12.2026)."""
import re, sys
p = sys.argv[1]
s = open(p).read()
reg = """[dusnet-reg]
type = registration
outbound_auth = dusnet-auth
server_uri = sip:[2a04:2100:0:100::71]
client_uri = sip:000387841322@[2a04:2100:0:100::71]
contact_user = 000387841322
retry_interval = 60
; short expiry keeps the Fritzbox IPv6 pinhole for incoming INVITEs open
expiration = 120
transport = transport-udp6
"""
s, n1 = re.subn(r";\[dusnet-reg\]\n(;[^\n]*\n)+", reg, s, count=1)
blk = re.search(r"\[dusnet-trunk\]\ntype = endpoint\n.*?\n\n", s, re.S)
t = blk.group(0)
t2 = (t.replace("context = from-dusnet", "context = hv-dusnet  ; hv PIN bot (09.12.2026), translator was from-dusnet")
       .replace("allow = g722,ulaw,alaw", "allow = g722,alaw,ulaw")
       .replace("from_user = 623", "from_user = 000387841322")
       .replace("transport = transport-udp6\n", "transport = transport-udp6\n; 16 kHz first: our codec order wins\n"
                "codec_prefs_incoming_offer = prefer:configured, operation:intersect, keep:all, transcode:allow\n"
                "codec_prefs_outgoing_offer = prefer:configured, operation:intersect, keep:all, transcode:allow\n"))
s = s.replace(t, t2)
open(p, "w").write(s)
print("registration enabled:", n1, "| trunk changed:", t != t2)

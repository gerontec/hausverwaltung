<?php
// endpoint for the Asterisk PIN bot on heissa (via VPN 10.8.0.1): POST caller=<caller id>
// action=request + file audio: spoken access request of an unknown caller.
// action=check: "listed" / "notlisted" / "badnumber" for the call guard, issues nothing.
// header X-HV-Call-Key = content of data/call_grant.key. Answer: "ok <username> <pin>" or "<reason>".
declare(strict_types=1);
require __DIR__ . '/../lib/core.php';
require __DIR__ . '/../lib/call_login.php';
header('Content-Type: text/plain; charset=utf-8');

$keyFile = __DIR__ . '/../data/call_grant.key';
$key = is_file($keyFile) ? trim((string)file_get_contents($keyFile)) : '';
$given = $_SERVER['HTTP_X_HV_CALL_KEY'] ?? '';
$ip = $_SERVER['REMOTE_ADDR'] ?? '';
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || $key === '' || !hash_equals($key, $given) || !in_array($ip, ['10.8.0.1', '127.0.0.1'], true)) {
    auth_log('CALLKEYFAIL', 'call_grant');
    http_response_code(403); exit("forbidden\n");
}
$caller = (string)($_POST['caller'] ?? '');
if (($_POST['action'] ?? '') === 'request') {           // spoken access request of a non-whitelisted caller
    $res = call_access_store($caller, $_FILES['audio'] ?? null, (string)($_POST['sip_ip'] ?? ''));
    auth_log('CALLREQ_' . strtoupper($res), preg_replace('/[^\d+]/', '', $caller));
    exit("$res\n");
}
if (($_POST['action'] ?? '') === 'check') {             // call guard: whitelisted? (no PIN, no side effects)
    exit(call_is_listed($caller) . "\n");
}
[$res, $user, $pin] = call_pin_issue($caller);
auth_log('CALLPIN_' . strtoupper($res), preg_replace('/[^\d+]/', '', $caller));
echo $res === 'ok' ? "ok $user $pin\n" : "$res\n";

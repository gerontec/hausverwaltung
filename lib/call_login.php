<?php
// login PIN by phone call: see sql/migrate_20261209_call_login.sql
declare(strict_types=1);

const CALL_LOGIN_NUMBER = '+49 8042 4967';
const CALL_PIN_TTL = 600;        // seconds a PIN stays valid
const CALL_PIN_MAX_TRIES = 3;    // wrong entries before the PIN is void

/** normalise a German/international phone number to E.164, null if implausible */
function call_norm_phone(string $s): ?string {
    $s = preg_replace('/[^\d+]/', '', $s);
    if (str_starts_with($s, '00')) $s = '+' . substr($s, 2);
    elseif (str_starts_with($s, '0')) $s = '+49' . substr($s, 1);
    elseif ($s !== '' && $s[0] !== '+') $s = '+' . $s;
    if (preg_match('/^\+490/', $s)) $s = '+49' . substr($s, 4);   // stray national 0 after the country code
    return preg_match('/^\+[1-9]\d{6,14}$/', $s) ? $s : null;
}

/** whitelist check without side effects (call guard: whitelisted numbers are never rate-blocked) */
function call_is_listed(string $callerRaw): string {
    $phone = call_norm_phone($callerRaw);
    if (!$phone) return 'badnumber';
    return val("SELECT 1 FROM call_login_whitelist w JOIN app_user u ON u.username=w.username
                WHERE w.phone=? AND w.active=1 AND u.locked=0", [$phone]) ? 'listed' : 'notlisted';
}

/** called by heissa (Asterisk AGI): new PIN for a whitelisted caller. Returns [result, username, pin]. */
function call_pin_issue(string $callerRaw): array {
    $phone = call_norm_phone($callerRaw);
    if (!$phone) return ['badnumber', '', ''];
    $user = val("SELECT w.username FROM call_login_whitelist w JOIN app_user u ON u.username=w.username
                 WHERE w.phone=? AND w.active=1 AND u.locked=0", [$phone]);
    if (!$user) return ['notlisted', '', ''];
    $pin = sprintf('%04d', random_int(0, 9999));
    q("UPDATE call_login_pin SET used_at=NOW() WHERE username=? AND used_at IS NULL", [$user]);   // only the newest PIN counts
    q("INSERT INTO call_login_pin (username, pin_hash, phone) VALUES (?,?,?)", [$user, password_hash($pin, PASSWORD_DEFAULT), $phone]);
    call_pin_sms($phone, $user, $pin);
    return ['ok', $user, $pin];
}

/** optional: also send username + PIN by SMS (config.ini [call] sms_pin = 1; off by default).
 *  The job is picked up by hv-sms.path -> tools/sms/send_sms_queue.py -> MR600 on kellertreppe. */
function call_pin_sms(string $phone, string $user, string $pin): void {
    $cfg = @parse_ini_file(__DIR__ . '/../data/config.ini', true) ?: [];
    if (empty($cfg['call']['sms_pin'])) return;
    $dir = __DIR__ . '/../data/sms_out';
    if (!is_dir($dir)) mkdir($dir, 02770, true);
    $text = "Hausverwaltung: Benutzer $user, Pin $pin (10 Minuten gueltig, einmalig). https://hv.heissa.de";
    $f = $dir . '/' . date('Ymd_His') . '_' . bin2hex(random_bytes(3)) . '.json';
    file_put_contents($f . '.tmp', json_encode(['to' => $phone, 'text' => $text]));
    rename($f . '.tmp', $f);                                 // atomic: the path unit only sees complete jobs
}

/** check username + PIN from the login form; on success the PIN is consumed. */
function call_pin_verify(string $user, string $pin): bool {
    $r = row("SELECT * FROM call_login_pin WHERE username=? AND used_at IS NULL AND tries<?
              AND created_at > NOW() - INTERVAL ? SECOND ORDER BY id DESC LIMIT 1", [$user, CALL_PIN_MAX_TRIES, CALL_PIN_TTL]);
    if (!$r) return false;
    if (!preg_match('/^\d{4}$/', $pin) || !password_verify($pin, $r['pin_hash'])) {
        q("UPDATE call_login_pin SET tries=tries+1 WHERE id=?", [$r['id']]);
        return false;
    }
    q("UPDATE call_login_pin SET used_at=NOW(), used_ip=? WHERE id=?", [$_SERVER['REMOTE_ADDR'] ?? '-', $r['id']]);
    return true;
}

const CALL_REQ_DIR = __DIR__ . '/../data/call_requests';

/** store the recording of a non-whitelisted caller */
function call_access_store(string $callerRaw, ?array $file, string $sipIp = ''): string {
    $phone = call_norm_phone($callerRaw) ?? 'unbekannt';
    if ($phone !== 'unbekannt' && (int)val("SELECT COUNT(*) FROM call_access_request WHERE phone=? AND created_at > NOW() - INTERVAL 1 DAY", [$phone]) >= 5) return 'ratelimit';
    $name = null;
    if ($file && ($file['error'] ?? 1) === UPLOAD_ERR_OK && $file['size'] > 2000 && $file['size'] < 8_000_000) {
        if (!is_dir(CALL_REQ_DIR)) mkdir(CALL_REQ_DIR, 02770, true);
        $name = date('Ymd_His') . '_' . bin2hex(random_bytes(4)) . '.wav';
        if (!move_uploaded_file($file['tmp_name'], CALL_REQ_DIR . '/' . $name)) $name = null;
    }
    $sipIp = preg_match('/^[0-9a-fA-F:.\[\]]{3,47}$/', $sipIp) ? trim($sipIp, '[]') : null;
    q("INSERT INTO call_access_request (phone, audio_file, sip_ip) VALUES (?,?,?)", [$phone, $name, $sipIp]);
    return 'stored';   // transcription + mail: tools/process_call_requests.py (cron as gh)
}

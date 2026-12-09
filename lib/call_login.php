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
    return ['ok', $user, $pin];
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

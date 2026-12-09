<?php
// admin: phone access requests (recording + transcript) and the phone whitelist for the PIN bot
require_once __DIR__ . '/../lib/call_login.php';
if (empty($_SESSION['is_admin'])) { http_response_code(403); exit('nur für Administratoren'); }

if (isset($_GET['audio'])) {                               // stream a recording
    $f = val("SELECT audio_file FROM call_access_request WHERE id=?", [(int)$_GET['audio']]);
    $path = $f ? CALL_REQ_DIR . '/' . basename($f) : '';
    if (!$path || !is_file($path)) { http_response_code(404); exit; }
    header('Content-Type: audio/wav'); header('Content-Length: ' . filesize($path)); readfile($path); exit;
}
if (is_post()) {
    $act = $_POST['_action'] ?? '';
    $id = (int)($_POST['id'] ?? 0);
    if ($act === 'approve') {
        $r = row("SELECT * FROM call_access_request WHERE id=?", [$id]);
        $user = $_POST['username'] ?? '';
        if ($r && val("SELECT 1 FROM app_user WHERE username=?", [$user]) && call_norm_phone($r['phone'])) {
            q("INSERT INTO call_login_whitelist (phone, username, note, active) VALUES (?,?,?,1)
               ON DUPLICATE KEY UPDATE username=VALUES(username), note=VALUES(note), active=1",
              [$r['phone'], $user, mb_substr('Anfrage #' . $id . ': ' . ($r['transcript'] ?? ''), 0, 250)]);
            q("UPDATE call_access_request SET status='approved', username=?, handled_by=?, handled_at=NOW() WHERE id=?", [$user, current_user(), $id]);
            flash("Rufnummer {$r['phone']} für $user freigeschaltet.");
        } else flash('Freigabe nicht möglich (Benutzer oder Rufnummer ungültig).', 'danger');
    } elseif ($act === 'reject') {
        q("UPDATE call_access_request SET status='rejected', handled_by=?, handled_at=NOW() WHERE id=?", [current_user(), $id]);
        flash('Anfrage abgelehnt.');
    } elseif ($act === 'spoken') {
        $sp = trim(preg_replace('/[^\p{L}\p{N} .,-]/u', '', $_POST['spoken_name'] ?? ''));
        q("UPDATE call_login_whitelist SET spoken_name=? WHERE id=?", [$sp !== '' ? mb_substr($sp, 0, 60) : null, $id]);
        flash('Aussprache gespeichert – die Ansage wird innerhalb einer Minute neu erzeugt.');
    } elseif ($act === 'toggle') {
        q("UPDATE call_login_whitelist SET active=1-active WHERE id=?", [$id]);
        flash('Whitelist geändert.');
    } elseif ($act === 'add') {
        $ph = call_norm_phone($_POST['phone'] ?? '');
        $user = $_POST['username'] ?? '';
        if ($ph && val("SELECT 1 FROM app_user WHERE username=?", [$user])) {
            q("INSERT INTO call_login_whitelist (phone, username, note) VALUES (?,?,?) ON DUPLICATE KEY UPDATE username=VALUES(username), note=VALUES(note), active=1",
              [$ph, $user, trim($_POST['note'] ?? '') ?: null]);
            flash("$ph für $user eingetragen.");
        } else flash('Rufnummer oder Benutzer ungültig.', 'danger');
    }
    redirect(url('callaccess'));
}
$users = rows("SELECT username, full_name FROM app_user WHERE locked=0 ORDER BY username");
$userSelect = function (string $sel = '') use ($users): string {
    $o = '<select class="form-select form-select-sm" name="username" style="width:11rem">';
    foreach ($users as $u) $o .= '<option value="' . h($u['username']) . '"' . ($u['username'] === $sel ? ' selected' : '') . '>' . h($u['username'] . ($u['full_name'] ? ' – ' . $u['full_name'] : '')) . '</option>';
    return $o . '</select>';
};
page_head('Telefon-Zugang'); ?>
<h1 class="h3 mb-3"><i class="bi bi-telephone me-2"></i>Telefon-Zugang (PIN per Anruf <?= h(CALL_LOGIN_NUMBER) ?>)</h1>
<div class="card mb-3"><div class="card-header">Zugangsanfragen</div>
 <table class="table table-sm mb-0 align-middle"><thead><tr><th>Zeit</th><th>Rufnummer</th><th>Aufnahme</th><th>genannte E-Mail / Abschrift</th><th>Status</th><th></th></tr></thead><tbody>
 <?php foreach (rows("SELECT * FROM call_access_request ORDER BY status='new' DESC, id DESC LIMIT 50") as $r): ?>
  <tr><td class="text-nowrap"><?= date('d.m.Y H:i', strtotime($r['created_at'])) ?></td><td class="text-nowrap"><?= h($r['phone']) ?></td>
   <td><?php if ($r['audio_file']): ?><audio controls preload="none" src="<?= url('callaccess', ['audio' => $r['id']]) ?>" style="height:2rem"></audio><?php endif; ?></td>
   <td class="small"><?php if ($r['spoken_email']): ?><b><?= h($r['spoken_email']) ?></b><br><?php endif; ?><?= $r['transcript'] !== null ? h($r['transcript']) : '<span class="text-muted">wird erstellt …</span>' ?><?php if ($r['sip_ip']): ?><br><span class="text-muted">SIP-IP <?= h($r['sip_ip']) ?></span><?php endif; ?></td>
   <td><?= $r['status'] === 'new' ? badge('neu', 'warning') : ($r['status'] === 'approved' ? badge('frei: ' . $r['username'], 'success') : badge('abgelehnt', 'secondary')) ?></td>
   <td class="text-end"><?php if ($r['status'] === 'new'): ?><form method="post" class="d-flex gap-1 justify-content-end"><?= csrf_field() ?><input type="hidden" name="id" value="<?= $r['id'] ?>">
    <?= $userSelect() ?><button class="btn btn-sm btn-success py-0" name="_action" value="approve">freigeben</button>
    <button class="btn btn-sm btn-outline-secondary py-0" name="_action" value="reject">ablehnen</button></form><?php endif; ?></td></tr>
 <?php endforeach; ?></tbody></table></div>
<div class="card"><div class="card-header">Freigeschaltete Rufnummern</div>
 <table class="table table-sm mb-0 align-middle"><thead><tr><th>Rufnummer</th><th>Benutzer</th><th>Bot sagt</th><th>Notiz</th><th>Status</th><th></th></tr></thead><tbody>
 <?php foreach (rows("SELECT * FROM call_login_whitelist ORDER BY phone") as $w): ?>
  <tr><td><?= h($w['phone']) ?></td><td><?= h($w['username']) ?></td>
   <td><form method="post" class="d-flex gap-1"><?= csrf_field() ?><input type="hidden" name="id" value="<?= $w['id'] ?>"><input type="hidden" name="_action" value="spoken">
    <input class="form-control form-control-sm py-0" style="width:8rem" name="spoken_name" value="<?= h($w['spoken_name']) ?>" placeholder="<?= h($w['username']) ?>"><button class="btn btn-sm btn-outline-secondary py-0">ok</button></form></td>
   <td class="small"><?= h($w['note']) ?></td><td><?= $w['active'] ? badge('aktiv', 'success') : badge('aus', 'secondary') ?></td>
   <td class="text-end"><form method="post"><?= csrf_field() ?><input type="hidden" name="id" value="<?= $w['id'] ?>"><button class="btn btn-sm btn-outline-secondary py-0" name="_action" value="toggle"><?= $w['active'] ? 'abschalten' : 'einschalten' ?></button></form></td></tr>
 <?php endforeach; ?></tbody></table>
 <form method="post" class="card-footer d-flex gap-2 flex-wrap"><?= csrf_field() ?><input type="hidden" name="_action" value="add">
  <input class="form-control form-control-sm" style="width:12rem" name="phone" placeholder="Rufnummer" inputmode="tel">
  <?= $userSelect() ?><input class="form-control form-control-sm" style="width:16rem" name="note" placeholder="Notiz">
  <button class="btn btn-sm btn-primary">eintragen</button></form></div>
<?php page_foot();

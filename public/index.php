<?php
// Hausverwaltung - front controller
declare(strict_types=1);
require __DIR__ . '/../lib/core.php';
require __DIR__ . '/../lib/entities.php';
require __DIR__ . '/../lib/layout.php';
require __DIR__ . '/../lib/calc.php';
require __DIR__ . '/../lib/bank.php';
require __DIR__ . '/../lib/config.php';
require __DIR__ . '/../lib/share.php';
require __DIR__ . '/../lib/report.php';

session_set_cookie_params(['httponly' => true, 'samesite' => 'Lax']);
session_name('hvsess');
session_start();

$p = preg_replace('/[^a-z_]/', '', $_GET['p'] ?? 'dashboard');
if (is_demo()) {   // public demo: no login, records can be added, the stock is protected (also by grants and triggers in the DB)
    $_SESSION['user'] = 'demo';
    $_SESSION['is_admin'] = false;
    if (is_post() && !demo_may_post($p)) { flash('Demo: Der Bestand ist geschützt. Ändern lassen sich neu angelegte Einträge und Wohnung 1, Löschen ist nicht möglich.', 'warning'); redirect('?' . ($_SERVER['QUERY_STRING'] ?? '')); }
    unset($_POST['_back']);
    unset($_GET['delete']);   // pages/soll.php deletes by GET
    if (in_array($p, ['login', 'logout', 'users', 'callaccess', 'mayan', 'share'], true)) redirect(url('dashboard'));
}
if ($p !== 'login' && $p !== 'share') require_login();   // share: password-free read-only link (key checked in pages/share.php)
csrf_check();

$file = __DIR__ . "/../pages/$p.php";
if (!is_file($file)) { http_response_code(404); $p = 'notfound'; $file = __DIR__ . '/../pages/notfound.php'; }
try {
    require $file;
} catch (PDOException $e) {
    error_log('hv: ' . $e->getMessage());
    if (!headers_sent()) page_head('Fehler');
    echo '<div class="alert alert-danger"><b>Datenbankfehler:</b> ' . h($e->getMessage()) . '</div>';
    page_foot();
}

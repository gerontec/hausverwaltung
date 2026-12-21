<?php
// config.php - local settings from data/config.ini (not in git), e.g.
//   [mayan]
//   ssh_host = user@mayan-host        ; host that runs tools/mayan_host/hv_mayan.py (keeps the Mayan token)
//   root_cabinet = 2                  ; Mayan cabinet id of the property (and its children)
declare(strict_types=1);

function cfg(string $section, string $key, mixed $default = null): mixed {
    static $ini = null;
    if ($ini === null) {
        $f = __DIR__ . '/../data/config.ini';
        $ini = is_file($f) ? (parse_ini_file($f, true, INI_SCANNER_TYPED) ?: []) : [];
    }
    return $ini[$section][$key] ?? $default;
}

/** public demo ([app] demo = 1): everybody is logged in as "demo", may add records and change added ones, not the stock */
function is_demo(): bool { return (bool)cfg('app', 'demo', false); }

const DEMO_MAX_ROWS = 20000;   // per table, against flooding; added records stay (no reset)

/** may a demo visitor change this record? Everything added after the initial load, and flat 1 (triggers: tools/demo_protect.sh) */
function demo_editable(string $e, int $id): bool {
    $base = json_decode((string)val("SELECT v FROM app_setting WHERE k='demo_base'"), true) ?: [];
    return isset($base[$e]) && ($id > $base[$e] || ($e === 'unit' && $id === 1));
}

/** POST requests allowed in the demo: add records, change the editable ones; everything else (also deleting) is refused */
function demo_may_post(string $p): bool {
    $act = $_POST['_action'] ?? 'save';
    if ($p === 'edit' && $act === 'save' && !empty($_GET['id'])) return demo_editable((string)($_GET['e'] ?? ''), (int)$_GET['id']);
    $table = match (true) {
        $p === 'edit' && $act === 'note' => 'note_log',
        $p === 'edit' && $act === 'save' && empty($_GET['id']) => $_GET['e'] ?? '',
        $p === 'account' && $act === 'add', $p === 'soll' => 'posting',
        $p === 'readings' => 'meter_reading',
        $p === 'weg' && $act === 'copy' => 'weg_budget',
        default => null,
    };
    if ($table === null || ($table !== 'note_log' && $table !== 'posting' && !isset(entities()[$table]) && $table !== 'meter_reading')) return false;
    if ($p === 'soll') {   // at most one year at once, not far into the future
        $from = $_POST['from'] ?? date('Y-m'); $to = $_POST['to'] ?? $from;
        if (!is_string($from) || !is_string($to) || $from < date('Y-m', strtotime('-1 year')) || $to > date('Y-m', strtotime('+1 year'))) return false;
    }
    return (int)val("SELECT COUNT(*) FROM `$table`") < DEMO_MAX_ROWS;
}

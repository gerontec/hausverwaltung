<?php
// Reporting: DATEV Export - Buchungsstapel (EXTF, SKR04) of one year for the tax adviser / taxsoma (Anlage V)
require_once __DIR__ . '/../lib/datev.php';
$year = (int)($_GET['year'] ?? date('Y') - 1);
[$B, $warn] = datev_bookings($year);

if (($_GET['download'] ?? '') === 'objekt') {
    header('Content-Type: application/json; charset=utf-8');
    header('Content-Disposition: attachment; filename="' . datev_objekt_filename($year) . '"');
    echo datev_objekt_json($year);
    exit;
}
if (isset($_GET['download'])) {
    header('Content-Type: text/csv; charset=windows-1252');
    header('Content-Disposition: attachment; filename="' . datev_filename($year) . '"');
    echo datev_csv($year, $B);
    exit;
}

$sums = datev_sums($B);
$kinds = ['expense' => 'Ausgaben (nach Zahlungsdatum)', 'rent' => 'Miete', 'umlagen' => 'Umlagen', 'deposit' => 'Kaution', 'afa' => 'AfA'];
$byKind = [];
foreach ($B as $b) { $byKind[$b[7]] ??= [0.0, 0]; $byKind[$b[7]][0] += $b[0]; $byKind[$b[7]][1]++; }
$years = array_column(rows("SELECT DISTINCT YEAR(paid_date) y FROM expense WHERE paid_date IS NOT NULL UNION SELECT DISTINCT YEAR(posting_date) FROM posting ORDER BY 1 DESC"), 'y');
$eur = fn($v) => number_format((float)$v, 2, ',', '.');

page_head('DATEV Export');
?>
<div class="d-flex flex-wrap align-items-center gap-2 mb-3">
 <h1 class="h4 mb-0 me-3"><i class="bi bi-filetype-csv me-1"></i>DATEV Export</h1>
 <form class="d-flex gap-2" method="get">
  <input type="hidden" name="p" value="datev">
  <select name="year" class="form-select form-select-sm" onchange="this.form.submit()">
   <?php foreach ($years ?: [$year] as $y): ?><option<?= (int)$y === $year ? ' selected' : '' ?>><?= (int)$y ?></option><?php endforeach ?>
  </select>
 </form>
 <a class="btn btn-sm btn-primary" href="?p=datev&year=<?= $year ?>&download=1"><i class="bi bi-download me-1"></i><?= h(datev_filename($year)) ?></a>
 <a class="btn btn-sm btn-outline-primary" href="?p=datev&year=<?= $year ?>&download=objekt" title="Objektangaben für die Anlage V: Lage, Aktenzeichen, Wohnfläche"><i class="bi bi-download me-1"></i><?= h(datev_objekt_filename($year)) ?></a>
</div>
<p class="text-secondary small">Buchungsstapel im DATEV-Format (EXTF 700, SKR04) für <?= $year ?>: Ausgaben nach Zahlungsdatum (§ 11 EStG),
 Mieteingänge je Mietvertrag (aufgeteilt in Miete / Umlagen / Kaution nach den Soll-Stellungen des Jahres) und die AfA der Investitionen.
 taxsoma holt Buchungsstapel und Objektangaben selbst in einem Aufruf (Reiter „DATEV → Anlage V“, „Aus der Hausverwaltung abrufen“, API <code>api.php/anlage_v?year=<?= $year ?></code>); die Dateien hier sind für die Steuerberatung oder den Import von Hand. Konten je Kostenart unter <a href="?p=list&e=cost_type">Kostenarten</a>,
 übrige Konten in <code>data/config.ini [datev]</code>. Kontenzuordnung bitte mit der Steuerberatung abstimmen.
 Auch per API: <code>api.php/datev?year=<?= $year ?></code>.<br>
 Die <b>Objektangaben</b> (Lage, Aktenzeichen laut Grundsteuermessbescheid, Gesamtwohnfläche) kann der Buchungsstapel nicht tragen:
 zweite Datei <code>…_objekt.json</code> in denselben Ordner legen, taxsoma liest sie mit (API: <code>api.php/datev?year=<?= $year ?>&amp;objekt=1</code>).</p>
<?php foreach (datev_objekte($year)['objekte'] as $o): if (!$o['aktenzeichen'] || !$o['gesamtwohnflaeche']): ?>
<div class="alert alert-warning py-2 small">Liegenschaft „<?= h($o['bezeichnung']) ?>“: <?= !$o['aktenzeichen'] ? 'Aktenzeichen laut Grundsteuermessbescheid fehlt' : '' ?><?= !$o['aktenzeichen'] && !$o['gesamtwohnflaeche'] ? ', ' : '' ?><?= !$o['gesamtwohnflaeche'] ? 'Wohnfläche der Wohnungen fehlt' : '' ?>
 – <a href="?p=list&e=property">Stammdaten Liegenschaften</a>.</div>
<?php endif; endforeach ?>
<?php foreach ($warn as $w): ?><div class="alert alert-warning py-2 small"><?= h($w) ?></div><?php endforeach ?>
<div class="row g-3">
 <div class="col-lg-5">
  <table class="table table-sm">
   <thead><tr><th>Art</th><th class="text-end">Buchungen</th><th class="text-end">Summe €</th></tr></thead>
   <?php foreach ($kinds as $k => $t): if (!isset($byKind[$k])) continue; ?>
    <tr><td><?= h($t) ?></td><td class="text-end"><?= $byKind[$k][1] ?></td><td class="text-end"><?= $eur($byKind[$k][0]) ?></td></tr>
   <?php endforeach ?>
  </table>
 </div>
 <div class="col-lg-7">
  <table class="table table-sm">
   <thead><tr><th>Konto</th><th>Bezeichnung (SKR04)</th><th class="text-end">Soll €</th><th class="text-end">Haben €</th><th class="text-end">Anz.</th></tr></thead>
   <?php foreach ($sums as $k => $s): ?>
    <tr><td><?= h((string)$k) ?></td><td><?= h(DATEV_ACCOUNT_NAMES[$k] ?? '') ?></td><td class="text-end"><?= $s['soll'] ? $eur($s['soll']) : '' ?></td>
     <td class="text-end"><?= $s['haben'] ? $eur($s['haben']) : '' ?></td><td class="text-end"><?= $s['n'] ?></td></tr>
   <?php endforeach ?>
  </table>
 </div>
</div>
<?php page_foot();

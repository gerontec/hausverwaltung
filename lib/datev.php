<?php
// datev.php - DATEV Buchungsstapel (EXTF 700, format version 13, SKR04) of one calendar year:
//   expenses by payment date (§ 11 EStG), rent receipts per lease split into rent / Umlagen / deposit
//   by the charges of the year, AfA of the investments. Read by taxsoma (DATEV import -> Anlage V).
// Accounts: cost_type.datev_account per cost type, the rest in data/config.ini [datev] (defaults below).
declare(strict_types=1);
require_once __DIR__ . '/report.php';

const DATEV_DEFAULTS = [
    'berater' => 1001, 'mandant' => 1,            // DATEV adviser / client number (header only)
    'bank' => '1800', 'rent' => '4861', 'umlagen' => '4860', 'deposit' => '3500',
    'afa' => '6221', 'afa_counter' => '0230', 'expense_fallback' => '6300',
];
/** names of the SKR04 accounts the export uses (summary page only) */
const DATEV_ACCOUNT_NAMES = [
    '0230' => 'Bauten auf eigenen Grundstücken (AfA-Gegenkonto)', '1800' => 'Bank', '3500' => 'Sonstige Verbindlichkeiten (Kautionen)',
    '4860' => 'Grundstückserträge (Umlagen)', '4861' => 'Erlöse Vermietung, steuerfrei § 4 Nr. 12 UStG (Miete)',
    '6221' => 'Abschreibungen auf Gebäude', '6300' => 'Sonstige betriebliche Aufwendungen', '6320' => 'Heizung',
    '6325' => 'Gas, Strom, Wasser', '6330' => 'Reinigung', '6340' => 'Abgaben für Grundbesitz', '6345' => 'Sonstige Raumkosten',
    '6350' => 'Sonstige Grundstücksaufwendungen', '6400' => 'Versicherungen', '6450' => 'Reparaturen und Instandhaltung von Bauten',
    '6825' => 'Rechts- und Beratungskosten', '6830' => 'Buchführungskosten (Hausverwaltung)', '6855' => 'Nebenkosten des Geldverkehrs', '7680' => 'Grundsteuer',
];
const DATEV_COLUMNS = ['Umsatz (ohne Soll/Haben-Kz)', 'Soll/Haben-Kennzeichen', 'WKZ Umsatz', 'Kurs', 'Basis-Umsatz', 'WKZ Basis-Umsatz',
    'Konto', 'Gegenkonto (ohne BU-Schlüssel)', 'BU-Schlüssel', 'Belegdatum', 'Belegfeld 1', 'Belegfeld 2', 'Skonto', 'Buchungstext',
    'Postensperre', 'Diverse Adressnummer', 'Geschäftspartnerbank', 'Sachverhalt', 'Zinssperre', 'Beleglink'];

function datev_cfg(string $k): mixed { return cfg('datev', $k, DATEV_DEFAULTS[$k]); }

/** all column names of the Buchungsstapel (125 in format version 13) */
function datev_columns(): array {
    $c = DATEV_COLUMNS;
    for ($i = 1; $i <= 8; $i++) array_push($c, "Beleginfo - Art $i", "Beleginfo - Inhalt $i");
    array_push($c, 'KOST1 - Kostenstelle', 'KOST2 - Kostenstelle', 'Kost-Menge', 'EU-Land u. UStID (Bestimmung)', 'EU-Steuersatz (Bestimmung)',
        'Abw. Versteuerungsart', 'Sachverhalt L+L', 'Funktionsergänzung L+L', 'BU 49 Hauptfunktionstyp', 'BU 49 Hauptfunktionsnummer', 'BU 49 Funktionsergänzung');
    for ($i = 1; $i <= 20; $i++) array_push($c, "Zusatzinformation - Art $i", "Zusatzinformation- Inhalt $i");
    array_push($c, 'Stück', 'Gewicht', 'Zahlweise', 'Forderungsart', 'Veranlagungsjahr', 'Zugeordnete Fälligkeit', 'Skontotyp', 'Auftragsnummer',
        'Buchungstyp', 'USt-Schlüssel (Anzahlungen)', 'EU-Mitgliedstaat (Anzahlungen)', 'Sachverhalt L+L (Anzahlungen)', 'EU-Steuersatz (Anzahlungen)',
        'Erlöskonto (Anzahlungen)', 'Herkunft-Kz', 'Buchungs GUID', 'KOST-Datum', 'SEPA-Mandatsreferenz', 'Skontosperre', 'Gesellschaftername',
        'Beteiligtennummer', 'Identifikationsnummer', 'Zeichnernummer', 'Postensperre bis', 'Bezeichnung SoBil-Sachverhalt', 'Kennzeichen SoBil-Buchung',
        'Festschreibung', 'Leistungsdatum', 'Datum Zuord. Steuerperiode', 'Fälligkeit', 'Generalumkehr (GU)', 'Steuersatz', 'Land',
        'Abrechnungsreferenz', 'BVV-Position', 'EU-Mitgliedstaat u. UStID (Ursprung)', 'EU-Steuersatz (Ursprung)', 'Abw. Skontokonto');
    return $c;
}

/**
 * bookings of one year: list of [amount (>0 = Soll on konto), konto, gegenkonto, date Y-m-d, beleg, text, info[art => inhalt], kind]
 * plus warnings. kind: expense | rent | umlagen | deposit | afa
 */
function datev_bookings(int $year): array {
    $B = []; $warn = [];
    $bank = (string)datev_cfg('bank');
    $from = "$year-01-01"; $to = "$year-12-31";

    // expenses, by payment date
    $ex = rows("SELECT e.*, c.code, c.name cname, c.datev_account, " . str_replace(['company', 'last_name', 'first_name'], ['p.company', 'p.last_name', 'p.first_name'], PERSON_LABEL_SQL) . " vendor
                FROM expense e JOIN cost_type c ON c.id=e.cost_type_id LEFT JOIN person p ON p.id=e.vendor_id
                WHERE e.paid_date BETWEEN ? AND ? ORDER BY e.paid_date, e.id", [$from, $to]);
    foreach ($ex as $e) {
        $acc = trim((string)$e['datev_account']);
        if ($acc === '') { $acc = (string)datev_cfg('expense_fallback'); $warn["nokonto{$e['code']}"] = "Kostenart {$e['code']} hat kein DATEV-Konto: gebucht auf $acc."; }
        $info = ['Kostenart' => "{$e['code']} {$e['cname']}"];
        if ($e['invoice_no']) $info['Rechnungs-Nr.'] = $e['invoice_no'];
        if ($e['invoice_date']) $info['Rechnungsdatum'] = date('d.m.Y', strtotime($e['invoice_date']));
        if ($e['vendor']) $info['Lieferant'] = $e['vendor'];
        if ($e['from_reserve']) $info['Hinweis'] = 'aus Rücklage';
        $B[] = [(float)$e['amount'], $acc, $bank, $e['paid_date'], "HV-A{$e['id']}", trim("{$e['code']} " . ($e['vendor'] ?: $e['text'] ?: $e['cname'])), $info, 'expense'];
    }
    $unpaid = (int)val("SELECT COUNT(*) FROM expense WHERE paid_date IS NULL AND YEAR(invoice_date)=?", [$year]);
    if ($unpaid) $warn['unpaid'] = "$unpaid Rechnung(en) mit Rechnungsdatum $year haben kein Zahlungsdatum und fehlen im Export.";

    // rent receipts per lease: payments of the year, split by the charges of the year
    $labels = fk_options('lease');
    $pay = rows("SELECT lease_id, SUM(amount) s, COUNT(*) n FROM posting WHERE kind='payment' AND lease_id IS NOT NULL AND posting_date BETWEEN ? AND ? GROUP BY lease_id", [$from, $to]);
    foreach ($pay as $p) {
        $lid = (int)$p['lease_id']; $P = (float)$p['s'];
        if (abs($P) < 0.005) continue;
        $ch = array_column(rows("SELECT category, SUM(amount) s FROM posting WHERE kind='charge' AND lease_id=? AND posting_date BETWEEN ? AND ? GROUP BY category", [$lid, $from, $to]), 's', 'category');
        $parts = ['rent' => max(0, (float)($ch['rent'] ?? 0) + (float)($ch['parking'] ?? 0)),
                  'umlagen' => max(0, (float)($ch['operating_advance'] ?? 0) + (float)($ch['settlement'] ?? 0)),
                  'deposit' => max(0, (float)($ch['deposit'] ?? 0))];
        $T = array_sum($parts);
        if ($T <= 0) { $parts = ['rent' => 1.0, 'umlagen' => 0.0, 'deposit' => 0.0]; $T = 1.0; $warn["nocharge$lid"] = "Mietvertrag „" . ($labels[$lid] ?? $lid) . "“: Zahlungen $year ohne Soll-Stellung, ganz als Miete gebucht."; }
        $amounts = []; $rest = round($P, 2);
        foreach (['umlagen', 'deposit'] as $k) { $amounts[$k] = round($P * $parts[$k] / $T, 2); $rest -= $amounts[$k]; }
        $amounts['rent'] = round($rest, 2);
        $pct = fn($k) => number_format(100 * $parts[$k] / $T, 0, ',', '') . ' %';
        $who = $labels[$lid] ?? "Mietvertrag $lid";
        foreach (['rent' => 'Miete', 'umlagen' => 'Umlagen', 'deposit' => 'Kaution'] as $k => $t) {
            if (abs($amounts[$k]) < 0.005) continue;
            $B[] = [$amounts[$k], $bank, (string)datev_cfg($k), "$year-12-31", "HV-M$lid", "$t $year $who",
                    ['Mietvertrag' => $who, 'Zahlungen' => "{$p['n']} Zahlungen " . number_format($P, 2, ',', '.') . ' €', 'Anteil' => "$t {$pct($k)} der Soll-Stellungen $year"], $k];
        }
    }

    // AfA
    foreach (rows("SELECT * FROM investment ORDER BY acquired_date, id") as $i) {
        $a = round(afa_year($i, $year), 2);
        if ($a <= 0) continue;
        $B[] = [$a, (string)datev_cfg('afa'), (string)datev_cfg('afa_counter'), "$year-12-31", "HV-I{$i['id']}", "AfA $year {$i['title']}",
                ['Investition' => $i['title'], 'AHK' => number_format((float)$i['amount'], 2, ',', '.') . ' €', 'AfA-Satz' => number_format((float)$i['afa_rate'], 2, ',', '') . ' %',
                 'Anschaffung' => date('d.m.Y', strtotime($i['acquired_date']))], 'afa'];
    }
    return [$B, array_values($warn)];
}

/** the Buchungsstapel as DATEV CSV (Windows-1252, semicolon, CRLF) */
function datev_csv(int $year, array $bookings): string {
    $q = fn(?string $s, int $max = 0) => '"' . str_replace('"', '""', $max ? mb_substr((string)$s, 0, $max) : (string)$s) . '"';
    $head = ['"EXTF"', 700, 21, '"Buchungsstapel"', 13, date('YmdHis') . '000', '', '"HV"', $q('Hausverwaltung'), '""',
             (int)datev_cfg('berater'), (int)datev_cfg('mandant'), "{$year}0101", 4, "{$year}0101", "{$year}1231",
             $q("HV $year"), '""', 1, 0, 0, '"EUR"', '', '""', '', '', '"04"', '', '', '""', '""'];
    $lines = [implode(';', $head), implode(';', array_map(fn($c) => $c, datev_columns()))];
    $ncol = count(datev_columns());
    foreach ($bookings as [$amt, $konto, $gegen, $date, $beleg, $text, $info]) {
        $r = array_fill(0, $ncol, '');
        $r[0] = number_format(abs($amt), 2, ',', '');
        $r[1] = $q($amt >= 0 ? 'S' : 'H');
        $r[2] = $q('EUR');
        $r[6] = $konto; $r[7] = $gegen;
        $r[9] = date('dm', strtotime($date));
        $r[10] = $q(preg_replace('/[^A-Za-z0-9$&%*+\-\/]/', '', $beleg), 36);
        $r[13] = $q($text, 60);
        $n = 0;
        foreach ($info as $art => $inhalt) {
            if ($n >= 8) break;
            $r[20 + 2 * $n] = $q($art, 20); $r[21 + 2 * $n] = $q((string)$inhalt, 210); $n++;
        }
        $r[113] = '0';   // Festschreibung: no
        $lines[] = implode(';', $r);
    }
    $out = implode("\r\n", $lines) . "\r\n";
    return iconv('UTF-8', 'Windows-1252//TRANSLIT', $out);
}

/** sums per account: [konto => [soll, haben, n]] */
function datev_sums(array $bookings): array {
    $s = [];
    foreach ($bookings as [$amt, $konto, $gegen]) {
        foreach ([[$konto, $amt], [$gegen, -$amt]] as [$k, $v]) {
            $s[$k] ??= ['soll' => 0.0, 'haben' => 0.0, 'n' => 0];
            if ($v >= 0) $s[$k]['soll'] += $v; else $s[$k]['haben'] -= $v;
            $s[$k]['n']++;
        }
    }
    ksort($s);
    return $s;
}

function datev_filename(int $year): string {
    return sprintf('EXTF_Buchungsstapel_HV_%d_%05d.csv', $year, (int)datev_cfg('mandant'));
}

// Master data of the let objects for the Anlage V, which a DATEV Buchungsstapel cannot carry
// (location, Aktenzeichen laut Grundsteuermessbescheid, total living area). Saved next to the CSV
// as <name>_objekt.json; taxsoma reads it automatically.
function datev_objekt_filename(int $year): string {
    return preg_replace('/\.csv$/', '_objekt.json', datev_filename($year));
}

function datev_objekte(int $year): array {
    $out = [];
    foreach (rows("SELECT p.id, p.name, p.street, p.zip, p.city, p.grundsteuer_az,
            SUM(u.kind='apartment') wohnungen, SUM(CASE WHEN u.kind='apartment' THEN u.living_area END) wohnflaeche
        FROM property p LEFT JOIN unit u ON u.property_id=p.id GROUP BY p.id ORDER BY p.id") as $p)
        $out[] = ['lfd_nr' => count($out) + 1, 'bezeichnung' => $p['name'], 'strasse' => $p['street'], 'plz' => $p['zip'],
            'ort' => $p['city'], 'aktenzeichen' => $p['grundsteuer_az'] ?: null,
            'wohnungen' => (int)$p['wohnungen'], 'gesamtwohnflaeche' => $p['wohnflaeche'] !== null ? round((float)$p['wohnflaeche'], 2) : null,
            'ferienwohnung' => 2, 'angehoerige' => 2, 'kurzfristig' => 2];
    return ['format' => 'hv-anlage-v-objekt', 'version' => 1, 'jahr' => $year,
        'buchungsstapel' => datev_filename($year), 'objekte' => $out];
}

function datev_objekt_json(int $year): string {
    return json_encode(datev_objekte($year), JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES) . "\n";
}

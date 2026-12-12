<?php
// openapi.php - OpenAPI 3.0 description of api.php, generated from lib/entities.php (no login: schema only, no data).
// Swagger UI: /api/docs/
declare(strict_types=1);
require __DIR__ . '/../lib/core.php';
require __DIR__ . '/../lib/entities.php';
require __DIR__ . '/../lib/config.php';
require __DIR__ . '/../lib/share.php';

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-cache');
header('Access-Control-Allow-Origin: *');

/** JSON schema of one entity field */
function field_schema(array $fd): array {
    [$label, $type] = $fd; $x = $fd[2] ?? null;
    $s = match ($type) {
        'int' => ['type' => 'integer'],
        'fk' => ['type' => 'integer', 'description' => "$label (ID → $x)"],
        'num', 'money' => ['type' => 'number'],
        'date' => ['type' => 'string', 'format' => 'date'],
        'bool' => ['type' => 'integer', 'enum' => [0, 1]],
        'enum' => ['type' => 'string', 'enum' => array_map('strval', array_keys($x)),
                   'description' => $label . ': ' . implode(', ', array_map(fn($k, $v) => ($k === '' ? "''" : $k) . " = $v", array_keys($x), $x))],
        default => ['type' => 'string'],
    };
    $s['description'] ??= $label;
    $s['nullable'] = true;
    return $s;
}

$E = entities();
$ref = fn(string $n) => ['$ref' => "#/components/schemas/$n"];
$json = fn(array $schema) => ['content' => ['application/json' => ['schema' => $schema]]];
$err = fn(string $d) => ['description' => $d] + $json($ref('Error'));
$idParam = ['name' => 'id', 'in' => 'path', 'required' => true, 'schema' => ['type' => 'integer', 'minimum' => 1]];

$schemas = [
    'Error' => ['type' => 'object', 'properties' => ['error' => ['type' => 'string']]],
    'Document' => ['type' => 'object', 'properties' => [
        'id' => ['type' => 'integer'], 'filename' => ['type' => 'string'], 'title' => ['type' => 'string', 'nullable' => true],
        'mime' => ['type' => 'string'], 'size' => ['type' => 'integer'], 'uploaded_at' => ['type' => 'string']]],
    'Note' => ['type' => 'object', 'properties' => ['created_at' => ['type' => 'string'], 'author' => ['type' => 'string'], 'text' => ['type' => 'string']]],
];
$tags = [];
$paths = [
    '/' => ['get' => ['tags' => ['_allgemein'], 'operationId' => 'schema', 'summary' => 'Entitäten und Felder (Schema), angemeldeter Benutzer',
        'responses' => ['200' => ['description' => 'Schema'] + $json(['type' => 'object', 'properties' => [
            'user' => ['type' => 'string'], 'entities' => ['type' => 'object', 'additionalProperties' => true]]]), '401' => $err('Token fehlt / ungültig')]]],
    '/doc/{id}' => ['get' => ['tags' => ['_allgemein'], 'operationId' => 'downloadDocument', 'summary' => 'Dokument herunterladen (ID aus _documents)',
        'parameters' => [$idParam],
        'responses' => ['200' => ['description' => 'Datei', 'content' => ['application/octet-stream' => ['schema' => ['type' => 'string', 'format' => 'binary']]]],
                        '404' => $err('nicht gefunden')]]],
    '/datev' => ['get' => ['tags' => ['_allgemein'], 'operationId' => 'datevExport', 'summary' => 'DATEV-Buchungsstapel (EXTF 700, SKR04) eines Jahres',
        'description' => 'Ausgaben nach Zahlungsdatum, Mieteingänge je Mietvertrag (Miete/Umlagen/Kaution), AfA. CSV in Windows-1252, wie Reiter „DATEV Export“.',
        'parameters' => [['name' => 'year', 'in' => 'query', 'required' => true, 'schema' => ['type' => 'integer', 'example' => 2024]],
            ['name' => 'objekt', 'in' => 'query', 'required' => false, 'description' => '1 = statt der CSV die Objektangaben für die Anlage V (Lage, Aktenzeichen laut Grundsteuermessbescheid, Gesamtwohnfläche) als JSON, Datei <name>_objekt.json neben die CSV legen', 'schema' => ['type' => 'integer', 'enum' => [0, 1]]]],
        'responses' => ['200' => ['description' => 'EXTF-CSV oder (objekt=1) Objektangaben-JSON', 'content' => ['text/csv' => ['schema' => ['type' => 'string']], 'application/json' => ['schema' => ['type' => 'object']]]], '400' => $err('Jahr fehlt')]]],
    '/anlage_v' => ['get' => ['tags' => ['_allgemein'], 'operationId' => 'anlageV', 'summary' => 'Alles für die Anlage V in einem Aufruf (für taxsoma)',
        'description' => 'Buchungsstapel wie /datev (als UTF-8-Text im Feld buchungsstapel), dazu die Objektangaben (wie /datev?objekt=1) und die Warnungen des Exports. taxsoma ruft das im Reiter „DATEV → Anlage V“ ab.',
        'parameters' => [['name' => 'year', 'in' => 'query', 'required' => true, 'schema' => ['type' => 'integer', 'example' => 2024]]],
        'responses' => ['200' => ['description' => 'JSON {format: hv-anlage-v, version, jahr, dateiname, buchungsstapel, objekt, warnungen}', 'content' => ['application/json' => ['schema' => ['type' => 'object']]]], '400' => $err('Jahr fehlt')]]],
];

foreach ($E as $e => $def) {
    $tags[] = ['name' => $e, 'description' => $def['title'] . (isset($def['hint']) ? ' – ' . $def['hint'] : '')];
    $props = array_map('field_schema', $def['fields']);
    $schemas["{$e}_input"] = ['type' => 'object', 'description' => $def['one'] . ' (nur bekannte Felder; leer/null löscht den Wert)',
                              'properties' => $props, 'additionalProperties' => false];
    $schemas[$e] = ['type' => 'object', 'properties' => ['id' => ['type' => 'integer', 'readOnly' => true]] + $props, 'additionalProperties' => true];
    $schemas["{$e}_full"] = ['allOf' => [$ref($e), ['type' => 'object', 'properties' => [
        '_label' => ['type' => 'string', 'nullable' => true],
        '_documents' => ['type' => 'array', 'items' => $ref('Document')],
        '_notes' => ['type' => 'array', 'items' => $ref('Note')]]]]];

    $filters = [];
    foreach ($def['fields'] as $k => $fd) {
        $s = field_schema($fd); unset($s['nullable']);
        $filters[] = ['name' => $k, 'in' => 'query', 'required' => false, 'description' => 'Filter: gleich (' . $fd[0] . ')', 'schema' => $s];
    }
    $paths["/$e"] = [
        'get' => ['tags' => [$e], 'operationId' => "list_$e", 'summary' => $def['title'] . ' auflisten',
            'parameters' => array_merge([
                ['name' => 'q', 'in' => 'query', 'description' => 'Volltext (LIKE) über Textfelder', 'schema' => ['type' => 'string']],
                ['name' => 'limit', 'in' => 'query', 'schema' => ['type' => 'integer', 'default' => 200, 'minimum' => 1, 'maximum' => 1000]],
                ['name' => 'offset', 'in' => 'query', 'schema' => ['type' => 'integer', 'default' => 0, 'minimum' => 0]],
            ], $filters),
            'responses' => ['200' => ['description' => 'Liste'] + $json(['type' => 'object', 'properties' => [
                'entity' => ['type' => 'string'], 'items' => ['type' => 'array', 'items' => $ref($e)]]])]],
        'post' => ['tags' => [$e], 'operationId' => "create_$e", 'summary' => $def['one'] . ' anlegen',
            'requestBody' => ['required' => true] + $json($ref("{$e}_input")),
            'responses' => ['201' => ['description' => 'angelegt'] + $json($ref("{$e}_full")), '400' => $err('ungültige Eingabe'), '409' => $err('Datenbankfehler (z. B. Fremdschlüssel)')]],
    ];
    $paths["/$e/{id}"] = [
        'parameters' => [$idParam],
        'get' => ['tags' => [$e], 'operationId' => "get_$e", 'summary' => $def['one'] . ' lesen (mit Dokumenten und Notizen)',
            'responses' => ['200' => ['description' => 'Datensatz'] + $json($ref("{$e}_full")), '404' => $err('nicht gefunden')]],
        'patch' => ['tags' => [$e], 'operationId' => "update_$e", 'summary' => $def['one'] . ' ändern (nur übergebene Felder)',
            'requestBody' => ['required' => true] + $json($ref("{$e}_input")),
            'responses' => ['200' => ['description' => 'geändert'] + $json($ref("{$e}_full")), '400' => $err('ungültige Eingabe'), '404' => $err('nicht gefunden')]],
        'delete' => ['tags' => [$e], 'operationId' => "delete_$e", 'summary' => $def['one'] . ' löschen',
            'responses' => ['200' => ['description' => 'gelöscht'] + $json(['type' => 'object', 'properties' => ['deleted' => ['type' => 'integer']]]),
                            '404' => $err('nicht gefunden'), '409' => $err('wird noch referenziert')]],
    ];
    $paths["/$e/{id}/upload"] = ['post' => ['tags' => [$e], 'operationId' => "upload_$e", 'summary' => 'Dokumente anhängen',
        'parameters' => [$idParam],
        'requestBody' => ['required' => true, 'content' => ['multipart/form-data' => ['schema' => ['type' => 'object', 'required' => ['file[]'], 'properties' => [
            'file[]' => ['type' => 'array', 'items' => ['type' => 'string', 'format' => 'binary']], 'title' => ['type' => 'string']]]]]],
        'responses' => ['201' => ['description' => 'hochgeladen'] + $json(['type' => 'object', 'properties' => ['uploaded' => ['type' => 'array', 'items' => ['type' => 'integer']]]])]]];
    $paths["/$e/{id}/note"] = ['post' => ['tags' => [$e], 'operationId' => "note_$e", 'summary' => 'Notiz ins Protokoll schreiben',
        'parameters' => [$idParam],
        'requestBody' => ['required' => true] + $json(['type' => 'object', 'required' => ['text'], 'properties' => ['text' => ['type' => 'string']]]),
        'responses' => ['201' => ['description' => 'ok'] + $json(['type' => 'object', 'properties' => ['ok' => ['type' => 'boolean']]])]]];
    if (isset(SHARE_ENTITIES[$e])) {
        $paths["/$e/{id}/share"] = ['post' => ['tags' => [$e], 'operationId' => "share_$e", 'summary' => 'Freigabe-Link (nur lesen, ohne Login) erzeugen',
            'parameters' => [$idParam],
            'requestBody' => ['required' => false] + $json(['type' => 'object', 'properties' => [
                'note' => ['type' => 'string', 'description' => 'für wen, z. B. Firma'], 'days' => ['type' => 'integer', 'default' => 90]]]),
            'responses' => ['201' => ['description' => 'Link (Key nur jetzt sichtbar)'] + $json(['type' => 'object', 'properties' => [
                'url' => ['type' => 'string'], 'expires_days' => ['type' => 'integer']]])]]];
    }
}

$spec = [
    'openapi' => '3.0.3',
    'info' => ['title' => 'Hausverwaltung API', 'version' => '1',
        'description' => "JSON-API der Hausverwaltung. Token anlegen auf dem Server: `php tools/api_token.php create <user> [notiz]`, "
            . "dann oben **Authorize** → `X-HV-Token` (empfohlen; `Authorization: Bearer` wird von der Proxy-Kette teils entfernt).\n\n"
            . "Jede Änderung schreibt einen Eintrag ins Notizprotokoll (Autor `api:<user>`). Fehlversuche landen im auth.log (fail2ban).\n\n"
            . "Alte Schreibweise mit Query-Parametern (`api.php?e=asset&id=1&action=note`) funktioniert weiterhin."],
    'servers' => [['url' => 'api.php', 'description' => 'diese Installation']],
    'security' => [['hvToken' => []], ['bearer' => []]],
    'tags' => array_merge([['name' => '_allgemein', 'description' => 'Schema, Dokument-Download, DATEV-Export']], $tags),
    'paths' => $paths,
    'components' => [
        'securitySchemes' => [
            'hvToken' => ['type' => 'apiKey', 'in' => 'header', 'name' => 'X-HV-Token'],
            'bearer' => ['type' => 'http', 'scheme' => 'bearer'],
        ],
        'schemas' => $schemas,
    ],
];
echo json_encode($spec, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_PRETTY_PRINT), "\n";

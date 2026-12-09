-- HeizkostenV / BK extensions (21.11.2026)
ALTER TABLE cost_type
  ADD COLUMN IF NOT EXISTS tax35a ENUM('none','service','craft') NOT NULL DEFAULT 'none' AFTER weg_key,
  ADD COLUMN IF NOT EXISTS allocatable_until DATE NULL AFTER tax35a,
  ADD COLUMN IF NOT EXISTS heat_plant TINYINT(1) NOT NULL DEFAULT 0 AFTER allocatable_until;  -- cost of the central heating plant (split by para 9 HeizkostenV)
ALTER TABLE lease ADD COLUMN IF NOT EXISTS no_alloc VARCHAR(120) NULL AFTER parking_unit_id;   -- cost type codes not agreed in the lease
ALTER TABLE meter ADD COLUMN IF NOT EXISTS purpose ENUM('','ww_energy','heat_total','fuel') NOT NULL DEFAULT '' AFTER kind;

-- settings per settlement period (heating costs)
CREATE TABLE IF NOT EXISTS hk_setting (
  id INT AUTO_INCREMENT PRIMARY KEY,
  period_from DATE NOT NULL,
  period_to DATE NOT NULL,
  mode ENUM('brunata','own') NOT NULL DEFAULT 'brunata',
  advances ENUM('ist','soll') NOT NULL DEFAULT 'ist',
  fuel_kind ENUM('gas_hs','gas_hi','oil','district','heatpump','other') NOT NULL DEFAULT 'gas_hs',
  fuel_kwh DECIMAL(12,1) NULL,            -- total energy used by the plant in the period (gas bill kWh)
  ww_method ENUM('meter','formula','area','none') NOT NULL DEFAULT 'meter',
  ww_temp DECIMAL(4,1) NOT NULL DEFAULT 60,
  co2_kg DECIMAL(12,1) NULL,              -- CO2 emissions of the fuel bill (kg)
  co2_cost DECIMAL(12,2) NULL,            -- CO2 costs contained in the fuel bill (EUR)
  note TEXT,
  UNIQUE KEY (period_from, period_to)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- per-user results of the metering service (Brunata), imported from "Übersicht aller Nutzerabrechnungen"
CREATE TABLE IF NOT EXISTS hk_result (
  id INT AUTO_INCREMENT PRIMARY KEY,
  period_from DATE NOT NULL,
  period_to DATE NOT NULL,
  unit_id INT NOT NULL,
  seg_from DATE NOT NULL,
  seg_to DATE NOT NULL,
  user_name VARCHAR(160),
  cost_code VARCHAR(10) NOT NULL,
  label VARCHAR(120),
  basis VARCHAR(120),
  amount DECIMAL(12,2) NOT NULL,
  source VARCHAR(80),
  KEY (period_from, period_to),
  FOREIGN KEY (unit_id) REFERENCES unit(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

UPDATE cost_type SET tax35a='service' WHERE code IN ('HW','GR','GA');
UPDATE cost_type SET tax35a='craft' WHERE code IN ('SK','SO','IH','HZ','WW');
UPDATE cost_type SET allocatable_until='2024-06-30' WHERE code='TV';
UPDATE cost_type SET heat_plant=1 WHERE code IN ('HZ','HPV');
UPDATE meter SET purpose='ww_energy', factor=1000 WHERE unit_id IS NULL AND kind='heat' AND note LIKE '%Warmwasserbereitung%';

-- Reporting (22.11.2026): acquisition / production costs (Anschaffungs- und Herstellungskosten) for yield and AfA
CREATE TABLE IF NOT EXISTS investment (
  id INT AUTO_INCREMENT PRIMARY KEY,
  property_id INT NOT NULL,
  building_id INT NULL,                 -- NULL = whole property
  unit_ids VARCHAR(255) NULL,           -- comma separated unit ids; set = allocate only to these units
  kind ENUM('land','purchase','renovation','extension','other') NOT NULL DEFAULT 'purchase',
  title VARCHAR(200) NOT NULL,
  acquired_date DATE NOT NULL,          -- start of depreciation (month of acquisition / completion)
  amount DECIMAL(14,2) NOT NULL,
  afa_rate DECIMAL(5,2) NOT NULL DEFAULT 0,   -- % per year, linear; 0 = no depreciation (land)
  source VARCHAR(200),                  -- e.g. balance sheet account
  note TEXT,
  KEY (property_id),
  FOREIGN KEY (property_id) REFERENCES property(id),
  FOREIGN KEY (building_id) REFERENCES building(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- DATEV export (09.12.2026): SKR04 expense account per cost type; defaults only where still empty.
-- taxsoma maps the accounts to Anlage V: 7680/6320/6325/6330/6340/6345/6400 = umgelegte Kosten,
-- 6450 = Erhaltung, 6825/6830/6855 = Verwaltungskosten, 6300/6350 = sonstige. Check them with the tax adviser.
ALTER TABLE cost_type ADD COLUMN IF NOT EXISTS datev_account VARCHAR(8) NULL AFTER tax35a;
UPDATE cost_type SET datev_account = CASE code
  WHEN 'GS' THEN '7680' WHEN 'WA' THEN '6325' WHEN 'EW' THEN '6325' WHEN 'HZ' THEN '6320' WHEN 'WW' THEN '6320'
  WHEN 'HPV' THEN '6325' WHEN 'MU' THEN '6340' WHEN 'GR' THEN '6330' WHEN 'GA' THEN '6345' WHEN 'AS' THEN '6325'
  WHEN 'SK' THEN '6345' WHEN 'VS' THEN '6400' WHEN 'HW' THEN '6345' WHEN 'TV' THEN '6345' WHEN 'WP' THEN '6345'
  WHEN 'SO' THEN '6345' WHEN 'STB' THEN '6340' WHEN 'VW' THEN '6830' WHEN 'IH' THEN '6450' WHEN 'RB' THEN '6825'
  WHEN 'BK' THEN '6855' WHEN 'NS' THEN '6300' WHEN 'ST' THEN '6350' END
WHERE datev_account IS NULL;
UPDATE cost_type SET datev_account='6830' WHERE code='VW' AND datev_account='6300';   -- first default of 09.12.2026

-- property: file number of the Grundsteuermessbescheid (Finanzamt, not the municipality's Kassenzeichen), Anlage V line 6
ALTER TABLE property ADD COLUMN IF NOT EXISTS grundsteuer_az VARCHAR(40) NULL AFTER land_area;

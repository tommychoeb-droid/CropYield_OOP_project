-- Removes ONLY the demonstration data (farms whose name ends with " (Demo)" and everything below them).
-- Run in pgAdmin Query Tool as your ADMIN login (the app login deliberately cannot delete).
-- Reference data added by the demo (districts, crops, varieties, seasons) is left in place: it is harmless.
SET search_path = cropyield, public;
BEGIN;
DELETE FROM production_records WHERE planting_id IN (
    SELECT cp.planting_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
    JOIN plots p ON p.plot_id = pc.plot_id JOIN farms f ON f.farm_id = p.farm_id WHERE right(f.farm_name, 7) = ' (Demo)');
DELETE FROM crop_plantings WHERE cycle_id IN (
    SELECT pc.cycle_id FROM production_cycles pc JOIN plots p ON p.plot_id = pc.plot_id
    JOIN farms f ON f.farm_id = p.farm_id WHERE right(f.farm_name, 7) = ' (Demo)');
DELETE FROM production_cycles WHERE plot_id IN (
    SELECT p.plot_id FROM plots p JOIN farms f ON f.farm_id = p.farm_id WHERE right(f.farm_name, 7) = ' (Demo)');
DELETE FROM plots WHERE farm_id IN (SELECT farm_id FROM farms WHERE right(farm_name, 7) = ' (Demo)');
CREATE TEMP TABLE demo_farmers ON COMMIT DROP AS
    SELECT DISTINCT farmer_id FROM farms WHERE right(farm_name, 7) = ' (Demo)';
DELETE FROM farms WHERE right(farm_name, 7) = ' (Demo)';
DELETE FROM farmers WHERE farmer_id IN (SELECT farmer_id FROM demo_farmers)
  AND NOT EXISTS (SELECT 1 FROM farms f WHERE f.farmer_id = farmers.farmer_id);
COMMIT;

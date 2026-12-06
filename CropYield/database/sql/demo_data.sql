-- =====================================================================================
-- CropYield DEMONSTRATION DATA  (run once, in pgAdmin Query Tool, as your admin login)
-- All demo farms end with " (Demo)" so they are always identifiable.
-- This is sample data for presenting the application. It is NOT real field data.
-- Safe to re-run: it does nothing if demo farms already exist.
-- Remove it later with database/sql/remove_demo_data.sql
-- =====================================================================================
SET search_path = cropyield, public;

DO $demo$
DECLARE
    v_id bigint;
BEGIN
    IF EXISTS (SELECT 1 FROM farms WHERE right(farm_name, 7) = ' (Demo)') THEN
        RAISE NOTICE 'Demo data already present - nothing done.';
        RETURN;
    END IF;

    -- ---- reference data (added only if missing) ----------------------------------------
    INSERT INTO districts (district_name) VALUES ('Bo'),('Kenema'),('Bombali'),('Port Loko'),('Tonkolili'),('Kailahun')
        ON CONFLICT (district_name) DO NOTHING;
    INSERT INTO crops (crop_name) VALUES ('Rice'),('Maize'),('Cassava'),('Groundnut'),('Sweet potato')
        ON CONFLICT (crop_name) DO NOTHING;
    INSERT INTO crop_varieties (crop_id, variety_name)
        SELECT c.crop_id, v.variety FROM (VALUES
            ('Rice','ROK 3'),('Rice','NERICA L19'),('Rice','Local upland'),
            ('Maize','Obatanpa'),('Maize','Local white'),
            ('Cassava','Local bitter'),('Cassava','TME 419'),
            ('Groundnut','Local Spanish'),('Groundnut','Virginia type'),
            ('Sweet potato','Local orange')) AS v(crop, variety)
        JOIN crops c ON c.crop_name = v.crop
        ON CONFLICT (crop_id, variety_name) DO NOTHING;
    INSERT INTO seasons (season_name, season_year) VALUES ('Rainy season',2025),('Dry season',2026),('Rainy season',2026)
        ON CONFLICT (season_name, season_year) DO NOTHING;

    -- ---- 12 farmers, one farm each ----------------------------------------------------
    INSERT INTO farmers (farmer_name) VALUES
        ('Mohamed Sesay'),
        ('Fatmata Conteh'),
        ('Ibrahim Bangura'),
        ('Mariama Koroma'),
        ('Abdul Turay'),
        ('Isatu Jalloh'),
        ('Alhaji Mansaray'),
        ('Hawa Sankoh'),
        ('Sorie Kargbo'),
        ('Musu Fofanah'),
        ('Saidu Bah'),
        ('Kadiatu Samura');
    INSERT INTO farms (farmer_id, farm_name)
        SELECT f.farmer_id, v.farm || ' (Demo)' FROM (VALUES
            ('Mohamed Sesay','Njala Road Farm'),
            ('Fatmata Conteh','Kamakwie Valley Farm'),
            ('Ibrahim Bangura','Lungi Hill Farm'),
            ('Mariama Koroma','Gondama Farm'),
            ('Abdul Turay','Mile 91 Farm'),
            ('Isatu Jalloh','Daru Plains Farm'),
            ('Alhaji Mansaray','Makeni Ridge Farm'),
            ('Hawa Sankoh','Segbwema Farm'),
            ('Sorie Kargbo','Magburaka Farm'),
            ('Musu Fofanah','Rokupr Swamp Farm'),
            ('Saidu Bah','Pendembu Farm'),
            ('Kadiatu Samura','Yele Farm')) AS v(farmer, farm)
        JOIN LATERAL (SELECT farmer_id FROM farmers WHERE farmer_name = v.farmer ORDER BY farmer_id DESC LIMIT 1) f ON true;
    -- ---- 16 plots (one has an unknown area on purpose) -----------------------------------
    INSERT INTO plots (farm_id, district_id, plot_name, locality, plot_area_ha, primary_soil_type)
        SELECT fm.farm_id, d.district_id, v.plot, v.loc, v.area, v.soil FROM (VALUES
            ('Njala Road Farm (Demo)','Plot A','Bo','Lowland swamp',NULL,NULL),
            ('Njala Road Farm (Demo)','Plot B','Bo','Hillside',2.0,'Silty loam'),
            ('Kamakwie Valley Farm (Demo)','Plot A','Bombali','Upper field',4.0,'Clay'),
            ('Kamakwie Valley Farm (Demo)','Plot B','Bombali','Upper field',3.0,NULL),
            ('Lungi Hill Farm (Demo)','Plot A','Port Loko','Roadside',NULL,'Silty loam'),
            ('Lungi Hill Farm (Demo)','Plot B','Port Loko','Village edge',2.0,'Laterite'),
            ('Gondama Farm (Demo)','Plot A','Bo','Village edge',2.0,'Laterite'),
            ('Gondama Farm (Demo)','Plot B','Bo','Lowland swamp',NULL,NULL),
            ('Mile 91 Farm (Demo)','Plot A','Tonkolili','Village edge',1.5,'Clay'),
            ('Daru Plains Farm (Demo)','Plot A','Kenema','Lowland swamp',NULL,'Clay'),
            ('Makeni Ridge Farm (Demo)','Plot A','Bombali','Roadside',2.0,'Laterite'),
            ('Segbwema Farm (Demo)','Plot A','Kailahun','Near the river',3.0,'Clay'),
            ('Magburaka Farm (Demo)','Plot A','Tonkolili','Upper field',4.0,'Loam'),
            ('Rokupr Swamp Farm (Demo)','Plot A','Port Loko','Near the river',NULL,'Silty loam'),
            ('Pendembu Farm (Demo)','Plot A','Kailahun','Upper field',4.0,'Silty loam'),
            ('Yele Farm (Demo)','Plot A','Tonkolili','Village edge',1.5,'Loam')) AS v(farm, plot, dist, loc, area, soil)
        JOIN farms fm ON fm.farm_name = v.farm
        JOIN districts d ON d.district_name = v.dist;
    -- ---- 35 production cycles ---------------------------------------------------------
    INSERT INTO production_cycles (plot_id, season_id, cycle_start_date, cycle_end_date, rainfall_mm)
        SELECT pl.plot_id, s.season_id, v.start_d, v.end_d, v.rain FROM (VALUES
            ('Njala Road Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-22',DATE '2025-10-28',1379.4),
            ('Njala Road Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-19',DATE '2026-04-25',257.9),
            ('Njala Road Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-10',NULL,1172.9),
            ('Njala Road Farm (Demo)','Plot B','Rainy season',2025,DATE '2025-05-18',DATE '2025-10-28',1600.7),
            ('Njala Road Farm (Demo)','Plot B','Dry season',2026,DATE '2026-01-19',DATE '2026-04-25',NULL),
            ('Njala Road Farm (Demo)','Plot B','Rainy season',2026,DATE '2026-05-10',NULL,1421.4),
            ('Kamakwie Valley Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-18',DATE '2025-10-28',1366.4),
            ('Kamakwie Valley Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-13',DATE '2026-04-25',135.8),
            ('Kamakwie Valley Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-13',NULL,389.8),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2025,DATE '2025-05-19',DATE '2025-10-28',793.1),
            ('Kamakwie Valley Farm (Demo)','Plot B','Dry season',2026,DATE '2026-01-18',DATE '2026-04-25',168.4),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2026,DATE '2026-05-13',NULL,1015.3),
            ('Lungi Hill Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-22',DATE '2025-10-28',1317.8),
            ('Lungi Hill Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-20',DATE '2026-04-25',258.1),
            ('Lungi Hill Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-20',NULL,1313.0),
            ('Lungi Hill Farm (Demo)','Plot B','Rainy season',2025,DATE '2025-05-18',DATE '2025-10-28',585.0),
            ('Lungi Hill Farm (Demo)','Plot B','Dry season',2026,DATE '2026-01-10',DATE '2026-04-25',72.1),
            ('Lungi Hill Farm (Demo)','Plot B','Rainy season',2026,DATE '2026-05-15',NULL,534.3),
            ('Gondama Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-19',DATE '2026-04-25',75.2),
            ('Gondama Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-17',NULL,1046.0),
            ('Gondama Farm (Demo)','Plot B','Rainy season',2025,DATE '2025-05-12',DATE '2025-10-28',969.0),
            ('Gondama Farm (Demo)','Plot B','Dry season',2026,DATE '2026-01-19',DATE '2026-04-25',NULL),
            ('Mile 91 Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-17',DATE '2026-04-25',207.4),
            ('Mile 91 Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-11',NULL,1514.3),
            ('Daru Plains Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-19',DATE '2025-10-28',834.2),
            ('Makeni Ridge Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-24',DATE '2025-10-28',913.7),
            ('Makeni Ridge Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-22',DATE '2026-04-25',231.9),
            ('Makeni Ridge Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-15',NULL,618.3),
            ('Magburaka Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-11',DATE '2026-04-25',64.5),
            ('Magburaka Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-20',NULL,1472.9),
            ('Rokupr Swamp Farm (Demo)','Plot A','Dry season',2026,DATE '2026-01-14',DATE '2026-04-25',108.7),
            ('Rokupr Swamp Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-12',NULL,1514.3),
            ('Pendembu Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-13',NULL,1340.8),
            ('Yele Farm (Demo)','Plot A','Rainy season',2025,DATE '2025-05-13',DATE '2025-10-28',186.5),
            ('Yele Farm (Demo)','Plot A','Rainy season',2026,DATE '2026-05-11',NULL,NULL)) AS v(farm, plot, season, yr, start_d, end_d, rain)
        JOIN farms fm ON fm.farm_name = v.farm
        JOIN plots pl ON pl.farm_id = fm.farm_id AND pl.plot_name = v.plot
        JOIN seasons s ON s.season_name = v.season AND s.season_year = v.yr;
    -- ---- 54 crop plantings (several plots hold 2-3 crops: intercropping) ------------------
    INSERT INTO crop_plantings (cycle_id, variety_id, planting_date, planted_area_ha, expected_yield_t_ha,
                                water_management, production_system, fertilizer_notes, planting_notes)
        SELECT pc.cycle_id, cv.variety_id, v.pdate, v.parea, v.expd, v.water, v.sys, v.fert, '[DEMO] sample planting'
        FROM (VALUES
            ('Njala Road Farm (Demo)','Plot A','Rainy season',2025,'Groundnut','Local Spanish',DATE '2025-06-02',0.5,1.3,'Supplementary irrigation','Conventional',NULL),
            ('Njala Road Farm (Demo)','Plot A','Rainy season',2025,'Maize','Obatanpa',DATE '2025-05-26',0.4,2.13,'Rainfed','Conventional','Urea top-dressing'),
            ('Njala Road Farm (Demo)','Plot A','Dry season',2026,'Sweet potato','Local orange',DATE '2026-01-25',0.8,6.88,'Supplementary irrigation','Organic','Urea top-dressing'),
            ('Njala Road Farm (Demo)','Plot A','Rainy season',2026,'Maize','Local white',DATE '2026-05-24',1.5,2.51,'Supplementary irrigation','Conventional',NULL),
            ('Njala Road Farm (Demo)','Plot B','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-06-06',0.4,7.16,'Supplementary irrigation','Conventional',NULL),
            ('Njala Road Farm (Demo)','Plot B','Dry season',2026,'Groundnut','Local Spanish',DATE '2026-01-31',0.8,1.09,'Supplementary irrigation','Conventional',NULL),
            ('Njala Road Farm (Demo)','Plot B','Rainy season',2026,'Sweet potato','Local orange',DATE '2026-05-28',1.5,7.11,'Supplementary irrigation','Conventional',NULL),
            ('Njala Road Farm (Demo)','Plot B','Rainy season',2026,'Rice','ROK 3',DATE '2026-05-19',0.8,2.62,'Rainfed','Conventional',NULL),
            ('Kamakwie Valley Farm (Demo)','Plot A','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-05-25',1.2,5.77,'Rainfed','Conventional','NPK 15-15-15 at planting'),
            ('Kamakwie Valley Farm (Demo)','Plot A','Dry season',2026,'Groundnut','Local Spanish',DATE '2026-01-16',1.0,1.3,'Rainfed','Conventional',NULL),
            ('Kamakwie Valley Farm (Demo)','Plot A','Rainy season',2026,'Rice','Local upland',DATE '2026-06-06',1.2,2.82,'Rainfed','Organic',NULL),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2025,'Cassava','Local bitter',DATE '2025-05-29',0.4,10.33,'Rainfed','Conventional','Urea top-dressing'),
            ('Kamakwie Valley Farm (Demo)','Plot B','Dry season',2026,'Cassava','TME 419',DATE '2026-02-10',0.6,11.33,'Rainfed','Conventional',NULL),
            ('Kamakwie Valley Farm (Demo)','Plot B','Dry season',2026,'Sweet potato','Local orange',DATE '2026-02-02',0.4,6.87,'Rainfed','Conventional','NPK 15-15-15 at planting'),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2026,'Groundnut','Virginia type',DATE '2026-05-22',0.8,1.13,'Rainfed','Organic',NULL),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2026,'Rice','ROK 3',DATE '2026-05-17',1.2,3.06,'Rainfed','Conventional','Urea top-dressing'),
            ('Kamakwie Valley Farm (Demo)','Plot B','Rainy season',2026,'Cassava','Local bitter',DATE '2026-06-07',1.2,9.87,'Supplementary irrigation','Conventional','Urea top-dressing'),
            ('Lungi Hill Farm (Demo)','Plot A','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-06-14',1.5,6.44,'Rainfed','Conventional','Urea top-dressing'),
            ('Lungi Hill Farm (Demo)','Plot A','Rainy season',2025,'Cassava','Local bitter',DATE '2025-06-02',0.5,10.67,'Rainfed','Organic','NPK 15-15-15 at planting'),
            ('Lungi Hill Farm (Demo)','Plot A','Dry season',2026,'Rice','ROK 3',DATE '2026-02-06',0.8,2.66,'Rainfed','Conventional','Urea top-dressing'),
            ('Lungi Hill Farm (Demo)','Plot A','Dry season',2026,'Groundnut','Virginia type',DATE '2026-01-29',0.5,1.07,'Irrigated','Organic','NPK 15-15-15 at planting'),
            ('Lungi Hill Farm (Demo)','Plot A','Rainy season',2026,'Cassava','Local bitter',DATE '2026-06-10',0.8,11.09,'Rainfed','Conventional',NULL),
            ('Lungi Hill Farm (Demo)','Plot B','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-06-07',0.8,6.15,'Rainfed','Conventional',NULL),
            ('Lungi Hill Farm (Demo)','Plot B','Dry season',2026,'Groundnut','Virginia type',DATE '2026-02-02',1.2,1.28,'Rainfed','Conventional','Cow manure before planting'),
            ('Lungi Hill Farm (Demo)','Plot B','Dry season',2026,'Cassava','TME 419',DATE '2026-02-04',0.4,10.79,'Irrigated','Conventional','NPK 15-15-15 at planting'),
            ('Lungi Hill Farm (Demo)','Plot B','Rainy season',2026,'Sweet potato','Local orange',DATE '2026-06-05',1.0,6.23,'Rainfed','Conventional',NULL),
            ('Gondama Farm (Demo)','Plot A','Dry season',2026,'Sweet potato','Local orange',DATE '2026-02-03',0.8,6.09,'Rainfed','Conventional','Urea top-dressing'),
            ('Gondama Farm (Demo)','Plot A','Rainy season',2026,'Groundnut','Virginia type',DATE '2026-05-25',1.5,1.22,'Rainfed','Conventional','Cow manure before planting'),
            ('Gondama Farm (Demo)','Plot B','Rainy season',2025,'Rice','NERICA L19',DATE '2025-05-25',1.2,2.72,'Rainfed','Conventional','Urea top-dressing'),
            ('Gondama Farm (Demo)','Plot B','Rainy season',2025,'Maize','Local white',DATE '2025-05-28',1.5,2.61,'Supplementary irrigation','Conventional','Cow manure before planting'),
            ('Gondama Farm (Demo)','Plot B','Rainy season',2025,'Groundnut','Virginia type',DATE '2025-05-27',0.6,1.3,'Supplementary irrigation','Conventional','Cow manure before planting'),
            ('Gondama Farm (Demo)','Plot B','Dry season',2026,'Groundnut','Local Spanish',DATE '2026-02-12',0.5,1.21,'Supplementary irrigation','Organic','NPK 15-15-15 at planting'),
            ('Gondama Farm (Demo)','Plot B','Dry season',2026,'Cassava','Local bitter',DATE '2026-01-24',1.0,9.89,'Irrigated','Conventional','Urea top-dressing'),
            ('Mile 91 Farm (Demo)','Plot A','Dry season',2026,'Groundnut','Local Spanish',DATE '2026-02-01',0.5,1.31,'Rainfed','Conventional','Cow manure before planting'),
            ('Mile 91 Farm (Demo)','Plot A','Dry season',2026,'Maize','Local white',DATE '2026-01-26',0.6,2.3,'Rainfed','Conventional',NULL),
            ('Mile 91 Farm (Demo)','Plot A','Rainy season',2026,'Groundnut','Local Spanish',DATE '2026-05-22',0.4,1.19,'Rainfed','Conventional','Cow manure before planting'),
            ('Daru Plains Farm (Demo)','Plot A','Rainy season',2025,'Cassava','TME 419',DATE '2025-06-11',0.5,9.75,'Rainfed','Conventional',NULL),
            ('Daru Plains Farm (Demo)','Plot A','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-06-10',0.6,5.86,'Rainfed','Conventional',NULL),
            ('Makeni Ridge Farm (Demo)','Plot A','Rainy season',2025,'Sweet potato','Local orange',DATE '2025-05-29',0.8,6.03,'Rainfed','Conventional','Cow manure before planting'),
            ('Makeni Ridge Farm (Demo)','Plot A','Dry season',2026,'Rice','ROK 3',DATE '2026-02-14',0.4,2.49,'Irrigated','Organic','NPK 15-15-15 at planting'),
            ('Makeni Ridge Farm (Demo)','Plot A','Rainy season',2026,'Sweet potato','Local orange',DATE '2026-05-19',1.0,6.15,'Supplementary irrigation','Organic','NPK 15-15-15 at planting'),
            ('Magburaka Farm (Demo)','Plot A','Dry season',2026,'Rice','NERICA L19',DATE '2026-01-25',0.5,2.64,'Supplementary irrigation','Conventional','Urea top-dressing'),
            ('Magburaka Farm (Demo)','Plot A','Dry season',2026,'Sweet potato','Local orange',DATE '2026-01-18',0.8,6.61,'Rainfed','Conventional','Cow manure before planting'),
            ('Magburaka Farm (Demo)','Plot A','Dry season',2026,'Cassava','Local bitter',DATE '2026-01-24',0.8,10.05,'Supplementary irrigation','Conventional','NPK 15-15-15 at planting'),
            ('Magburaka Farm (Demo)','Plot A','Rainy season',2026,'Sweet potato','Local orange',DATE '2026-06-12',0.4,5.89,'Rainfed','Organic',NULL),
            ('Magburaka Farm (Demo)','Plot A','Rainy season',2026,'Cassava','Local bitter',DATE '2026-06-03',1.0,10.05,'Rainfed','Conventional',NULL),
            ('Rokupr Swamp Farm (Demo)','Plot A','Dry season',2026,'Maize','Local white',DATE '2026-02-02',1.5,2.46,'Supplementary irrigation','Conventional','Cow manure before planting'),
            ('Rokupr Swamp Farm (Demo)','Plot A','Rainy season',2026,'Groundnut','Local Spanish',DATE '2026-06-05',1.5,1.15,'Rainfed','Conventional',NULL),
            ('Rokupr Swamp Farm (Demo)','Plot A','Rainy season',2026,'Cassava','TME 419',DATE '2026-05-24',1.0,10.55,'Rainfed','Organic',NULL),
            ('Pendembu Farm (Demo)','Plot A','Rainy season',2026,'Maize','Local white',DATE '2026-05-27',0.4,2.62,'Rainfed','Organic','Urea top-dressing'),
            ('Pendembu Farm (Demo)','Plot A','Rainy season',2026,'Cassava','TME 419',DATE '2026-06-07',0.8,9.29,'Supplementary irrigation','Conventional',NULL),
            ('Pendembu Farm (Demo)','Plot A','Rainy season',2026,'Rice','Local upland',DATE '2026-05-28',0.5,2.67,'Supplementary irrigation','Organic','NPK 15-15-15 at planting'),
            ('Yele Farm (Demo)','Plot A','Rainy season',2025,'Groundnut','Virginia type',DATE '2025-06-05',0.8,1.2,'Rainfed','Conventional',NULL),
            ('Yele Farm (Demo)','Plot A','Rainy season',2026,'Rice','NERICA L19',DATE '2026-05-26',0.8,2.83,'Rainfed','Conventional','Urea top-dressing')) AS v(farm, plot, season, yr, crop, variety, pdate, parea, expd, water, sys, fert)
        JOIN farms fm ON fm.farm_name = v.farm
        JOIN plots pl ON pl.farm_id = fm.farm_id AND pl.plot_name = v.plot
        JOIN seasons s ON s.season_name = v.season AND s.season_year = v.yr
        JOIN production_cycles pc ON pc.plot_id = pl.plot_id AND pc.season_id = s.season_id
        JOIN crops c ON c.crop_name = v.crop
        JOIN crop_varieties cv ON cv.crop_id = c.crop_id AND cv.variety_name = v.variety;
    -- ---- 31 harvests, saved THROUGH THE STORED PROCEDURE (one is a zero-production harvest) --
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Local Spanish';
    CALL sp_record_harvest(v_id, DATE '2025-09-15', 0.425, 0.0, 'Crop failed: flooding after planting');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Maize' AND cv.variety_name = 'Obatanpa';
    CALL sp_record_harvest(v_id, DATE '2025-08-25', 0.4, 717.09, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2026-04-18', 0.72, 3769.32, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2025-10-06', 0.3, 1770.79, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Local Spanish';
    CALL sp_record_harvest(v_id, DATE '2026-04-19', 0.8, 898.49, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Njala Road Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2026
          AND c.crop_name = 'Rice' AND cv.variety_name = 'ROK 3';
    CALL sp_record_harvest(v_id, DATE '2026-08-16', 0.72, 1490.79, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Kamakwie Valley Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2025-08-30', 1.02, 6466.72, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Kamakwie Valley Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Local Spanish';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 1.0, 1192.66, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Kamakwie Valley Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'Local bitter';
    CALL sp_record_harvest(v_id, DATE '2025-10-06', 0.4, 2933.79, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Kamakwie Valley Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'TME 419';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.54, 3007.88, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Kamakwie Valley Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.3, 1482.85, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Lungi Hill Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2025-10-09', 1.35, 6040.87, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Lungi Hill Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Rice' AND cv.variety_name = 'ROK 3';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.6, 1113.07, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Lungi Hill Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Virginia type';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.375, 413.89, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Lungi Hill Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2025-08-23', 0.68, 3310.89, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Lungi Hill Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'TME 419';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.4, 3426.91, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Gondama Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.72, 4529.34, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Gondama Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Rice' AND cv.variety_name = 'NERICA L19';
    CALL sp_record_harvest(v_id, DATE '2025-09-17', 1.2, 1869.85, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Gondama Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Maize' AND cv.variety_name = 'Local white';
    CALL sp_record_harvest(v_id, DATE '2025-09-18', 1.5, 2439.65, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Gondama Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Virginia type';
    CALL sp_record_harvest(v_id, DATE '2025-09-17', 0.54, 383.98, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Gondama Farm (Demo)' AND pl.plot_name = 'Plot B' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'Local bitter';
    CALL sp_record_harvest(v_id, DATE '2026-04-09', 0.75, 4208.99, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Mile 91 Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Local Spanish';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.5, 565.05, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Daru Plains Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'TME 419';
    CALL sp_record_harvest(v_id, DATE '2025-09-19', 0.5, 2876.47, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Daru Plains Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2025-09-17', 0.51, 2918.9, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Makeni Ridge Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Rice' AND cv.variety_name = 'ROK 3';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.36, 684.93, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Magburaka Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Rice' AND cv.variety_name = 'NERICA L19';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.375, 984.93, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Magburaka Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 0.6, 3104.54, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Magburaka Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Cassava' AND cv.variety_name = 'Local bitter';
    CALL sp_record_harvest(v_id, DATE '2026-04-14', 0.72, 7466.49, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Magburaka Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2026
          AND c.crop_name = 'Sweet potato' AND cv.variety_name = 'Local orange';
    CALL sp_record_harvest(v_id, DATE '2026-09-20', 0.3, 1422.78, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Rokupr Swamp Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Dry season' AND s.season_year = 2026
          AND c.crop_name = 'Maize' AND cv.variety_name = 'Local white';
    CALL sp_record_harvest(v_id, DATE '2026-04-25', 1.5, 3497.82, '[DEMO] sample harvest');
    SELECT cp.planting_id INTO v_id FROM crop_plantings cp JOIN production_cycles pc ON pc.cycle_id = cp.cycle_id
        JOIN plots pl ON pl.plot_id = pc.plot_id JOIN farms fm ON fm.farm_id = pl.farm_id JOIN seasons s ON s.season_id = pc.season_id
        JOIN crop_varieties cv ON cv.variety_id = cp.variety_id JOIN crops c ON c.crop_id = cv.crop_id
        WHERE fm.farm_name = 'Yele Farm (Demo)' AND pl.plot_name = 'Plot A' AND s.season_name = 'Rainy season' AND s.season_year = 2025
          AND c.crop_name = 'Groundnut' AND cv.variety_name = 'Virginia type';
    CALL sp_record_harvest(v_id, DATE '2025-09-01', 0.8, 821.72, '[DEMO] sample harvest');

    -- spread the audit timestamps so the dashboard's "recent harvests" list reads naturally
    UPDATE production_records pr SET created_at = pr.harvest_date::timestamptz + interval '9 hours'
    WHERE pr.planting_id IN (SELECT cp.planting_id FROM crop_plantings cp WHERE cp.planting_notes = '[DEMO] sample planting');

    RAISE NOTICE 'Demo data loaded.';
END
$demo$;

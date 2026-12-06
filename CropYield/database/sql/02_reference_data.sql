--
-- PostgreSQL database dump
--

\restrict cQSuNepSCXVi8j9ebPwRhqrRdLM8XYkWI9kaK4SNS1CKBRtFnBFAkjSHAVZoQ35

-- Dumped from database version 18.6
-- Dumped by pg_dump version 18.6

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET transaction_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

--
-- Data for Name: crops; Type: TABLE DATA; Schema: cropyield; Owner: postgres
--

INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (1, 'Rice', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (2, 'Cassava', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (3, 'Maize', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (4, 'Groundnut', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (5, 'Sweet potato', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (6, 'Cocoa', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (7, 'Coffee', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (8, 'Oil palm', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (9, 'Millet', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (10, 'Sorghum', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (11, 'Yam', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (12, 'Pepper', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (13, 'Vegetables', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (14, 'Other', true);
INSERT INTO cropyield.crops (crop_id, crop_name, is_active) VALUES (58, 'Carrot', true);


--
-- Data for Name: crop_varieties; Type: TABLE DATA; Schema: cropyield; Owner: postgres
--

INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (1, 1, 'NERICA-L19', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (2, 3, 'Local', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (5, 1, 'Local upland', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (6, 1, 'NERICA L19', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (7, 1, 'ROK 3', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (8, 2, 'TME 419', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (9, 2, 'Local bitter', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (10, 3, 'Local white', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (11, 3, 'Obatanpa', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (12, 4, 'Virginia type', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (13, 4, 'Local Spanish', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (14, 5, 'Local orange', true);
INSERT INTO cropyield.crop_varieties (variety_id, crop_id, variety_name, is_active) VALUES (31, 58, 'growing carrot', true);


--
-- Data for Name: districts; Type: TABLE DATA; Schema: cropyield; Owner: postgres
--

INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (1, 'Bo', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (2, 'Bombali', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (3, 'Bonthe', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (4, 'Falaba', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (5, 'Kailahun', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (6, 'Kambia', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (7, 'Karene', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (8, 'Kenema', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (9, 'Koinadugu', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (10, 'Kono', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (11, 'Moyamba', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (12, 'Port Loko', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (13, 'Pujehun', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (14, 'Tonkolili', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (15, 'Western Area Rural', true);
INSERT INTO cropyield.districts (district_id, district_name, is_active) VALUES (16, 'Western Area Urban', true);


--
-- Data for Name: seasons; Type: TABLE DATA; Schema: cropyield; Owner: postgres
--

INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (1, '2025/2026 Dry season', 2025, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (2, '2026 Rainy season', 2026, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (3, '2026/2027 Dry season', 2026, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (4, '2027 Rainy season', 2027, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (9, 'Rainy season', 2025, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (10, 'Dry season', 2026, true);
INSERT INTO cropyield.seasons (season_id, season_name, season_year, is_active) VALUES (11, 'Rainy season', 2026, true);


--
-- Name: crop_varieties_variety_id_seq; Type: SEQUENCE SET; Schema: cropyield; Owner: postgres
--

SELECT pg_catalog.setval('cropyield.crop_varieties_variety_id_seq', 35, true);


--
-- Name: crops_crop_id_seq; Type: SEQUENCE SET; Schema: cropyield; Owner: postgres
--

SELECT pg_catalog.setval('cropyield.crops_crop_id_seq', 58, true);


--
-- Name: districts_district_id_seq; Type: SEQUENCE SET; Schema: cropyield; Owner: postgres
--

SELECT pg_catalog.setval('cropyield.districts_district_id_seq', 38, true);


--
-- Name: seasons_season_id_seq; Type: SEQUENCE SET; Schema: cropyield; Owner: postgres
--

SELECT pg_catalog.setval('cropyield.seasons_season_id_seq', 30, true);


--
-- PostgreSQL database dump complete
--

\unrestrict cQSuNepSCXVi8j9ebPwRhqrRdLM8XYkWI9kaK4SNS1CKBRtFnBFAkjSHAVZoQ35


--
-- PostgreSQL database dump
--

\restrict nkX70ETtFBVLnphSujj2ewVKdxDMZUHCSJjycO3gD2ablDJ7akdPZZ5Fnax4FIr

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
-- Name: cropyield; Type: SCHEMA; Schema: -; Owner: -
--

CREATE SCHEMA cropyield;


--
-- Name: fn_calculate_actual_yield(numeric, numeric); Type: FUNCTION; Schema: cropyield; Owner: -
--

CREATE FUNCTION cropyield.fn_calculate_actual_yield(p_harvested_production_kg numeric, p_actual_harvested_area_ha numeric) RETURNS numeric
    LANGUAGE sql IMMUTABLE PARALLEL SAFE
    AS $$
    SELECT CASE
        WHEN p_harvested_production_kg IS NULL
          OR p_actual_harvested_area_ha IS NULL
          OR p_harvested_production_kg < 0
          OR p_actual_harvested_area_ha <= 0
        THEN NULL::NUMERIC
        ELSE ROUND(
            (p_harvested_production_kg / 1000.0)
                / p_actual_harvested_area_ha,
            4
        )
    END;
$$;


--
-- Name: FUNCTION fn_calculate_actual_yield(p_harvested_production_kg numeric, p_actual_harvested_area_ha numeric); Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON FUNCTION cropyield.fn_calculate_actual_yield(p_harvested_production_kg numeric, p_actual_harvested_area_ha numeric) IS 'Calculates actual yield in tonnes per hectare from harvested kilograms and actual harvested hectares; returns NULL for missing inputs, negative production, or non-positive area.';


--
-- Name: fn_validate_crop_planting(); Type: FUNCTION; Schema: cropyield; Owner: -
--

CREATE FUNCTION cropyield.fn_validate_crop_planting() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_plot_id     BIGINT;
    v_cycle_start DATE;
    v_cycle_end   DATE;
    v_plot_area   NUMERIC(12,3);
BEGIN
    SELECT pc.plot_id, pc.cycle_start_date, pc.cycle_end_date
      INTO v_plot_id, v_cycle_start, v_cycle_end
      FROM cropyield.production_cycles AS pc
     WHERE pc.cycle_id = NEW.cycle_id
     FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Production cycle % does not exist.', NEW.cycle_id
            USING ERRCODE = '23503';
    END IF;

    SELECT p.plot_area_ha
      INTO v_plot_area
      FROM cropyield.plots AS p
     WHERE p.plot_id = v_plot_id
     FOR UPDATE;

    IF NEW.planting_date < v_cycle_start THEN
        RAISE EXCEPTION 'Planting date cannot be before the production-cycle start date.'
            USING ERRCODE = '23514';
    END IF;

    IF v_cycle_end IS NOT NULL AND NEW.planting_date > v_cycle_end THEN
        RAISE EXCEPTION 'Planting date cannot be after the production-cycle end date.'
            USING ERRCODE = '23514';
    END IF;

    IF v_plot_area IS NOT NULL AND NEW.planted_area_ha > v_plot_area THEN
        RAISE EXCEPTION
            'Planted area (%) cannot exceed the known plot area (% hectares).',
            NEW.planted_area_ha, v_plot_area
            USING ERRCODE = '23514';
    END IF;

    -- Editing planting facts must not invalidate an already-entered harvest.
    IF TG_OP = 'UPDATE' AND EXISTS (
        SELECT 1
        FROM cropyield.production_records AS pr
        WHERE pr.planting_id = NEW.planting_id
          AND (
                pr.harvest_date < NEW.planting_date
                OR pr.actual_harvested_area_ha > NEW.planted_area_ha
                OR (v_cycle_end IS NOT NULL AND pr.harvest_date > v_cycle_end)
          )
    ) THEN
        RAISE EXCEPTION
            'Planting changes would invalidate its existing production record.'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: fn_validate_plot_area_change(); Type: FUNCTION; Schema: cropyield; Owner: -
--

CREATE FUNCTION cropyield.fn_validate_plot_area_change() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
BEGIN
    IF NEW.plot_area_ha IS NOT NULL AND EXISTS (
        SELECT 1
        FROM cropyield.production_cycles AS pc
        JOIN cropyield.crop_plantings AS cp ON cp.cycle_id = pc.cycle_id
        WHERE pc.plot_id = NEW.plot_id
          AND cp.planted_area_ha > NEW.plot_area_ha
    ) THEN
        RAISE EXCEPTION
            'Plot area cannot be reduced below an existing individual crop planting area.'
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: fn_validate_production_cycle(); Type: FUNCTION; Schema: cropyield; Owner: -
--

CREATE FUNCTION cropyield.fn_validate_production_cycle() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_plot_area NUMERIC(12,3);
BEGIN
    IF TG_OP = 'UPDATE' THEN
        IF EXISTS (
            SELECT 1
            FROM cropyield.crop_plantings AS cp
            LEFT JOIN cropyield.production_records AS pr
              ON pr.planting_id = cp.planting_id
            WHERE cp.cycle_id = NEW.cycle_id
              AND (
                    cp.planting_date < NEW.cycle_start_date
                    OR (
                        NEW.cycle_end_date IS NOT NULL
                        AND (
                            cp.planting_date > NEW.cycle_end_date
                            OR pr.harvest_date > NEW.cycle_end_date
                        )
                    )
              )
        ) THEN
            RAISE EXCEPTION
                'Cycle dates would exclude an existing planting or harvest. Review the cycle and its records.'
                USING ERRCODE = '23514';
        END IF;

        IF NEW.plot_id IS DISTINCT FROM OLD.plot_id THEN
            SELECT p.plot_area_ha
              INTO v_plot_area
              FROM cropyield.plots AS p
             WHERE p.plot_id = NEW.plot_id
             FOR UPDATE;

            IF v_plot_area IS NOT NULL AND EXISTS (
                SELECT 1
                FROM cropyield.crop_plantings AS cp
                WHERE cp.cycle_id = NEW.cycle_id
                  AND cp.planted_area_ha > v_plot_area
            ) THEN
                RAISE EXCEPTION
                    'The selected plot is smaller than an existing crop planting area.'
                    USING ERRCODE = '23514';
            END IF;
        END IF;
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: fn_validate_production_record(); Type: FUNCTION; Schema: cropyield; Owner: -
--

CREATE FUNCTION cropyield.fn_validate_production_record() RETURNS trigger
    LANGUAGE plpgsql
    AS $$
DECLARE
    v_cycle_id        BIGINT;
    v_locked_cycle_id BIGINT;
    v_cycle_end       DATE;
    v_planting_date   DATE;
    v_planted_area    NUMERIC(12,3);
BEGIN
    SELECT cp.cycle_id
      INTO v_cycle_id
      FROM cropyield.crop_plantings AS cp
     WHERE cp.planting_id = NEW.planting_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Crop planting % does not exist.', NEW.planting_id
            USING ERRCODE = '23503';
    END IF;

    -- Lock the parent cycle, then re-read/lock the planting. The planting and
    -- cycle triggers use the same parent-first locking strategy.
    SELECT pc.cycle_id, pc.cycle_end_date
      INTO v_locked_cycle_id, v_cycle_end
      FROM cropyield.production_cycles AS pc
     WHERE pc.cycle_id = v_cycle_id
     FOR UPDATE;

    SELECT cp.planting_date, cp.planted_area_ha, cp.cycle_id
      INTO v_planting_date, v_planted_area, v_cycle_id
      FROM cropyield.crop_plantings AS cp
     WHERE cp.planting_id = NEW.planting_id
     FOR UPDATE;

    IF v_cycle_id IS DISTINCT FROM v_locked_cycle_id THEN
        RAISE EXCEPTION
            'The planting cycle changed during validation. Retry the production-record operation.'
            USING ERRCODE = '40001';
    END IF;

    IF NEW.harvest_date < v_planting_date THEN
        RAISE EXCEPTION 'Harvest date cannot be before planting date.'
            USING ERRCODE = '23514';
    END IF;

    IF v_cycle_end IS NOT NULL AND NEW.harvest_date > v_cycle_end THEN
        RAISE EXCEPTION 'Harvest date cannot be after the production-cycle end date.'
            USING ERRCODE = '23514';
    END IF;

    IF NEW.actual_harvested_area_ha > v_planted_area THEN
        RAISE EXCEPTION
            'Actual harvested area (%) cannot exceed planted area (% hectares).',
            NEW.actual_harvested_area_ha, v_planted_area
            USING ERRCODE = '23514';
    END IF;

    RETURN NEW;
END;
$$;


--
-- Name: sp_record_harvest(bigint, date, numeric, numeric, text); Type: PROCEDURE; Schema: cropyield; Owner: -
--

CREATE PROCEDURE cropyield.sp_record_harvest(IN p_planting_id bigint, IN p_harvest_date date, IN p_actual_harvested_area_ha numeric, IN p_harvested_production_kg numeric, IN p_production_notes text DEFAULT NULL::text)
    LANGUAGE plpgsql
    AS $$

DECLARE
    v_production_id BIGINT;
    v_constraint_name TEXT;

BEGIN

    INSERT INTO cropyield.production_records (
        planting_id,
        harvest_date,
        actual_harvested_area_ha,
        harvested_production_kg,
        production_notes
    )
    VALUES (
        p_planting_id,
        p_harvest_date,
        p_actual_harvested_area_ha,
        p_harvested_production_kg,
        p_production_notes
    )
    RETURNING production_id
    INTO v_production_id;

    RAISE NOTICE
        'Harvest record created successfully. Production ID: %, Planting ID: %',
        v_production_id,
        p_planting_id;

EXCEPTION

    WHEN unique_violation THEN

        GET STACKED DIAGNOSTICS
            v_constraint_name = CONSTRAINT_NAME;

        IF v_constraint_name = 'uq_production_records_planting' THEN

            RAISE EXCEPTION
                'A production record already exists for planting ID %.',
                p_planting_id
                USING ERRCODE = '23505',
                      CONSTRAINT = v_constraint_name;

        ELSE
            RAISE;
        END IF;

END;
$$;


SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: crop_plantings; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.crop_plantings (
    planting_id bigint NOT NULL,
    cycle_id bigint NOT NULL,
    variety_id bigint NOT NULL,
    planting_date date NOT NULL,
    planted_area_ha numeric(12,3) NOT NULL,
    expected_yield_t_ha numeric(12,4),
    water_management character varying(60) NOT NULL,
    production_system character varying(40) NOT NULL,
    fertilizer_notes text,
    pest_notes text,
    planting_notes text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ck_crop_plantings_area_positive CHECK ((planted_area_ha > (0)::numeric)),
    CONSTRAINT ck_crop_plantings_expected_yield_positive CHECK (((expected_yield_t_ha IS NULL) OR (expected_yield_t_ha > (0)::numeric))),
    CONSTRAINT ck_crop_plantings_notes_not_blank CHECK ((((fertilizer_notes IS NULL) OR (btrim(fertilizer_notes) <> ''::text)) AND ((pest_notes IS NULL) OR (btrim(pest_notes) <> ''::text)) AND ((planting_notes IS NULL) OR (btrim(planting_notes) <> ''::text)))),
    CONSTRAINT ck_crop_plantings_production_system CHECK (((production_system)::text = ANY ((ARRAY['Conventional'::character varying, 'Organic'::character varying])::text[]))),
    CONSTRAINT ck_crop_plantings_water_management CHECK (((water_management)::text = ANY ((ARRAY['Rainfed'::character varying, 'Irrigated'::character varying, 'Supplementary irrigation'::character varying])::text[])))
);


--
-- Name: TABLE crop_plantings; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON TABLE cropyield.crop_plantings IS 'One crop planted within a production cycle. A planting may exist before harvest.';


--
-- Name: COLUMN crop_plantings.planted_area_ha; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON COLUMN cropyield.crop_plantings.planted_area_ha IS 'Area attributed to this crop at planting. Legacy OOP 1 harvested_area_ha maps here.';


--
-- Name: crop_plantings_planting_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.crop_plantings ALTER COLUMN planting_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.crop_plantings_planting_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: crop_varieties; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.crop_varieties (
    variety_id bigint NOT NULL,
    crop_id bigint NOT NULL,
    variety_name character varying(100) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_crop_varieties_name_not_blank CHECK ((btrim((variety_name)::text) <> ''::text))
);


--
-- Name: crop_varieties_variety_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.crop_varieties ALTER COLUMN variety_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.crop_varieties_variety_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: crops; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.crops (
    crop_id bigint NOT NULL,
    crop_name character varying(80) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_crops_name_not_blank CHECK ((btrim((crop_name)::text) <> ''::text))
);


--
-- Name: crops_crop_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.crops ALTER COLUMN crop_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.crops_crop_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: districts; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.districts (
    district_id bigint NOT NULL,
    district_name character varying(80) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_districts_name_not_blank CHECK ((btrim((district_name)::text) <> ''::text))
);


--
-- Name: districts_district_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.districts ALTER COLUMN district_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.districts_district_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: farmers; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.farmers (
    farmer_id bigint NOT NULL,
    farmer_name character varying(120) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_farmers_name_not_blank CHECK ((btrim((farmer_name)::text) <> ''::text))
);


--
-- Name: farmers_farmer_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.farmers ALTER COLUMN farmer_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.farmers_farmer_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: farms; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.farms (
    farm_id bigint NOT NULL,
    farmer_id bigint NOT NULL,
    farm_name character varying(120) NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_farms_name_not_blank CHECK ((btrim((farm_name)::text) <> ''::text))
);


--
-- Name: farms_farm_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.farms ALTER COLUMN farm_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.farms_farm_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: legacy_record_crosswalk; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.legacy_record_crosswalk (
    legacy_source_record_id bigint NOT NULL,
    planting_id bigint NOT NULL,
    legacy_farm_plot_label character varying(120) NOT NULL,
    CONSTRAINT ck_legacy_crosswalk_label_not_blank CHECK ((btrim((legacy_farm_plot_label)::text) <> ''::text))
);


--
-- Name: TABLE legacy_record_crosswalk; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON TABLE cropyield.legacy_record_crosswalk IS 'Migration-only mapping from original OOP 1 crop_records.id to a new crop planting.';


--
-- Name: plots; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.plots (
    plot_id bigint NOT NULL,
    farm_id bigint NOT NULL,
    district_id bigint NOT NULL,
    plot_name character varying(120) NOT NULL,
    locality character varying(150),
    plot_area_ha numeric(12,3),
    primary_soil_type character varying(60),
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_plots_area_positive_when_known CHECK (((plot_area_ha IS NULL) OR (plot_area_ha > (0)::numeric))),
    CONSTRAINT ck_plots_locality_not_blank CHECK (((locality IS NULL) OR (btrim((locality)::text) <> ''::text))),
    CONSTRAINT ck_plots_name_not_blank CHECK ((btrim((plot_name)::text) <> ''::text)),
    CONSTRAINT ck_plots_soil_not_blank CHECK (((primary_soil_type IS NULL) OR (btrim((primary_soil_type)::text) <> ''::text)))
);


--
-- Name: plots_plot_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.plots ALTER COLUMN plot_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.plots_plot_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: production_cycles; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.production_cycles (
    cycle_id bigint NOT NULL,
    plot_id bigint NOT NULL,
    season_id bigint NOT NULL,
    cycle_start_date date NOT NULL,
    cycle_end_date date,
    rainfall_mm numeric(10,2),
    CONSTRAINT ck_production_cycles_end_after_start CHECK (((cycle_end_date IS NULL) OR (cycle_end_date >= cycle_start_date))),
    CONSTRAINT ck_production_cycles_rainfall_nonnegative CHECK (((rainfall_mm IS NULL) OR (rainfall_mm >= (0)::numeric)))
);


--
-- Name: production_cycles_cycle_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.production_cycles ALTER COLUMN cycle_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.production_cycles_cycle_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: production_records; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.production_records (
    production_id bigint NOT NULL,
    planting_id bigint NOT NULL,
    harvest_date date NOT NULL,
    actual_harvested_area_ha numeric(12,3) NOT NULL,
    harvested_production_kg numeric(14,2) NOT NULL,
    production_notes text,
    created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP NOT NULL,
    CONSTRAINT ck_production_records_area_positive CHECK ((actual_harvested_area_ha > (0)::numeric)),
    CONSTRAINT ck_production_records_notes_not_blank CHECK (((production_notes IS NULL) OR (btrim(production_notes) <> ''::text))),
    CONSTRAINT ck_production_records_production_nonnegative CHECK ((harvested_production_kg >= (0)::numeric))
);


--
-- Name: TABLE production_records; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON TABLE cropyield.production_records IS 'One combined harvest outcome per planting. No row means not harvested; zero kg means harvested with zero production.';


--
-- Name: COLUMN production_records.actual_harvested_area_ha; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON COLUMN cropyield.production_records.actual_harvested_area_ha IS 'Area actually harvested for this crop; it may be less than planted_area_ha.';


--
-- Name: production_records_production_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.production_records ALTER COLUMN production_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.production_records_production_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: seasons; Type: TABLE; Schema: cropyield; Owner: -
--

CREATE TABLE cropyield.seasons (
    season_id bigint NOT NULL,
    season_name character varying(60) NOT NULL,
    season_year smallint NOT NULL,
    is_active boolean DEFAULT true NOT NULL,
    CONSTRAINT ck_seasons_name_not_blank CHECK ((btrim((season_name)::text) <> ''::text)),
    CONSTRAINT ck_seasons_year_positive CHECK ((season_year > 0))
);


--
-- Name: seasons_season_id_seq; Type: SEQUENCE; Schema: cropyield; Owner: -
--

ALTER TABLE cropyield.seasons ALTER COLUMN season_id ADD GENERATED BY DEFAULT AS IDENTITY (
    SEQUENCE NAME cropyield.seasons_season_id_seq
    START WITH 1
    INCREMENT BY 1
    NO MINVALUE
    NO MAXVALUE
    CACHE 1
);


--
-- Name: v_actual_yield_by_planting; Type: VIEW; Schema: cropyield; Owner: -
--

CREATE VIEW cropyield.v_actual_yield_by_planting AS
 SELECT cp.planting_id,
    pr.production_id,
    f.farmer_name,
    fa.farm_name,
    d.district_name,
    p.plot_name,
    s.season_name,
    s.season_year,
    c.crop_name,
    cv.variety_name,
    cp.planting_date,
    pr.harvest_date,
    cp.expected_yield_t_ha,
    cp.planted_area_ha,
    pr.actual_harvested_area_ha,
    pr.harvested_production_kg,
    cropyield.fn_calculate_actual_yield(pr.harvested_production_kg, pr.actual_harvested_area_ha) AS actual_yield_t_ha,
        CASE
            WHEN (pr.harvested_production_kg = (0)::numeric) THEN 'HARVESTED - ZERO PRODUCTION'::text
            ELSE 'HARVESTED'::text
        END AS harvest_status,
    pr.production_notes
   FROM (((((((((cropyield.production_records pr
     JOIN cropyield.crop_plantings cp ON ((cp.planting_id = pr.planting_id)))
     JOIN cropyield.production_cycles pc ON ((pc.cycle_id = cp.cycle_id)))
     JOIN cropyield.plots p ON ((p.plot_id = pc.plot_id)))
     JOIN cropyield.districts d ON ((d.district_id = p.district_id)))
     JOIN cropyield.farms fa ON ((fa.farm_id = p.farm_id)))
     JOIN cropyield.farmers f ON ((f.farmer_id = fa.farmer_id)))
     JOIN cropyield.seasons s ON ((s.season_id = pc.season_id)))
     JOIN cropyield.crop_varieties cv ON ((cv.variety_id = cp.variety_id)))
     JOIN cropyield.crops c ON ((c.crop_id = cv.crop_id)));


--
-- Name: VIEW v_actual_yield_by_planting; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON VIEW cropyield.v_actual_yield_by_planting IS 'One row per completed harvest, including zero-production harvests; calculates actual yield in tonnes per hectare.';


--
-- Name: v_crop_planting_status; Type: VIEW; Schema: cropyield; Owner: -
--

CREATE VIEW cropyield.v_crop_planting_status AS
 SELECT cp.planting_id,
    pr.production_id,
    f.farmer_name,
    fa.farm_name,
    d.district_name,
    p.plot_name,
    p.locality,
    s.season_name,
    s.season_year,
    pc.cycle_start_date,
    pc.cycle_end_date,
    c.crop_name,
    cv.variety_name,
    cp.planting_date,
    cp.planted_area_ha,
    cp.expected_yield_t_ha,
    cp.water_management,
    cp.production_system,
    pr.harvest_date,
    pr.actual_harvested_area_ha,
    pr.harvested_production_kg,
        CASE
            WHEN (pr.production_id IS NULL) THEN 'NOT HARVESTED'::text
            WHEN (pr.harvested_production_kg = (0)::numeric) THEN 'HARVESTED - ZERO PRODUCTION'::text
            ELSE 'HARVESTED'::text
        END AS harvest_status,
        CASE
            WHEN (pr.production_id IS NULL) THEN NULL::numeric
            ELSE cropyield.fn_calculate_actual_yield(pr.harvested_production_kg, pr.actual_harvested_area_ha)
        END AS actual_yield_t_ha,
    pr.production_notes
   FROM (((((((((cropyield.crop_plantings cp
     JOIN cropyield.production_cycles pc ON ((pc.cycle_id = cp.cycle_id)))
     JOIN cropyield.plots p ON ((p.plot_id = pc.plot_id)))
     JOIN cropyield.districts d ON ((d.district_id = p.district_id)))
     JOIN cropyield.farms fa ON ((fa.farm_id = p.farm_id)))
     JOIN cropyield.farmers f ON ((f.farmer_id = fa.farmer_id)))
     JOIN cropyield.seasons s ON ((s.season_id = pc.season_id)))
     JOIN cropyield.crop_varieties cv ON ((cv.variety_id = cp.variety_id)))
     JOIN cropyield.crops c ON ((c.crop_id = cv.crop_id)))
     LEFT JOIN cropyield.production_records pr ON ((pr.planting_id = cp.planting_id)));


--
-- Name: VIEW v_crop_planting_status; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON VIEW cropyield.v_crop_planting_status IS 'One row per crop planting, including pending and completed harvests, with actual yield and explicit harvest status.';


--
-- Name: v_production_cycle_summary; Type: VIEW; Schema: cropyield; Owner: -
--

CREATE VIEW cropyield.v_production_cycle_summary AS
 SELECT pc.cycle_id,
    f.farmer_name,
    fa.farm_name,
    d.district_name,
    p.plot_name,
    s.season_name,
    s.season_year,
    pc.cycle_start_date,
    pc.cycle_end_date,
    pc.rainfall_mm,
    count(cp.planting_id) AS total_plantings,
    count(pr.production_id) AS completed_harvests,
    count(cp.planting_id) FILTER (WHERE (pr.production_id IS NULL)) AS pending_harvests,
    count(pr.production_id) FILTER (WHERE (pr.harvested_production_kg = (0)::numeric)) AS zero_production_harvests,
    round(COALESCE(sum(pr.actual_harvested_area_ha), (0)::numeric), 3) AS sum_of_crop_harvested_area_ha,
    COALESCE(sum(pr.harvested_production_kg), (0)::numeric) AS total_production_kg,
    round(((COALESCE(sum(pr.harvested_production_kg), (0)::numeric) / 1000.0) / NULLIF(sum(pr.actual_harvested_area_ha), (0)::numeric)), 4) AS weighted_actual_yield_t_ha
   FROM (((((((cropyield.production_cycles pc
     JOIN cropyield.plots p ON ((p.plot_id = pc.plot_id)))
     JOIN cropyield.districts d ON ((d.district_id = p.district_id)))
     JOIN cropyield.farms fa ON ((fa.farm_id = p.farm_id)))
     JOIN cropyield.farmers f ON ((f.farmer_id = fa.farmer_id)))
     JOIN cropyield.seasons s ON ((s.season_id = pc.season_id)))
     LEFT JOIN cropyield.crop_plantings cp ON ((cp.cycle_id = pc.cycle_id)))
     LEFT JOIN cropyield.production_records pr ON ((pr.planting_id = cp.planting_id)))
  GROUP BY pc.cycle_id, f.farmer_name, fa.farm_name, d.district_name, p.plot_name, s.season_name, s.season_year, pc.cycle_start_date, pc.cycle_end_date, pc.rainfall_mm;


--
-- Name: VIEW v_production_cycle_summary; Type: COMMENT; Schema: cropyield; Owner: -
--

COMMENT ON VIEW cropyield.v_production_cycle_summary IS 'One row per production cycle with planting, harvest, production, crop-specific harvested-area sum and weighted actual-yield metrics.';


--
-- Name: crop_plantings pk_crop_plantings; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_plantings
    ADD CONSTRAINT pk_crop_plantings PRIMARY KEY (planting_id);


--
-- Name: crop_varieties pk_crop_varieties; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_varieties
    ADD CONSTRAINT pk_crop_varieties PRIMARY KEY (variety_id);


--
-- Name: crops pk_crops; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crops
    ADD CONSTRAINT pk_crops PRIMARY KEY (crop_id);


--
-- Name: districts pk_districts; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.districts
    ADD CONSTRAINT pk_districts PRIMARY KEY (district_id);


--
-- Name: farmers pk_farmers; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.farmers
    ADD CONSTRAINT pk_farmers PRIMARY KEY (farmer_id);


--
-- Name: farms pk_farms; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.farms
    ADD CONSTRAINT pk_farms PRIMARY KEY (farm_id);


--
-- Name: legacy_record_crosswalk pk_legacy_record_crosswalk; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.legacy_record_crosswalk
    ADD CONSTRAINT pk_legacy_record_crosswalk PRIMARY KEY (legacy_source_record_id);


--
-- Name: plots pk_plots; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.plots
    ADD CONSTRAINT pk_plots PRIMARY KEY (plot_id);


--
-- Name: production_cycles pk_production_cycles; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_cycles
    ADD CONSTRAINT pk_production_cycles PRIMARY KEY (cycle_id);


--
-- Name: production_records pk_production_records; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_records
    ADD CONSTRAINT pk_production_records PRIMARY KEY (production_id);


--
-- Name: seasons pk_seasons; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.seasons
    ADD CONSTRAINT pk_seasons PRIMARY KEY (season_id);


--
-- Name: crop_varieties uq_crop_varieties_crop_name; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_varieties
    ADD CONSTRAINT uq_crop_varieties_crop_name UNIQUE (crop_id, variety_name);


--
-- Name: crops uq_crops_crop_name; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crops
    ADD CONSTRAINT uq_crops_crop_name UNIQUE (crop_name);


--
-- Name: districts uq_districts_district_name; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.districts
    ADD CONSTRAINT uq_districts_district_name UNIQUE (district_name);


--
-- Name: legacy_record_crosswalk uq_legacy_crosswalk_planting; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.legacy_record_crosswalk
    ADD CONSTRAINT uq_legacy_crosswalk_planting UNIQUE (planting_id);


--
-- Name: production_records uq_production_records_planting; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_records
    ADD CONSTRAINT uq_production_records_planting UNIQUE (planting_id);


--
-- Name: seasons uq_seasons_name_year; Type: CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.seasons
    ADD CONSTRAINT uq_seasons_name_year UNIQUE (season_name, season_year);


--
-- Name: ix_crop_plantings_cycle_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_crop_plantings_cycle_id ON cropyield.crop_plantings USING btree (cycle_id);


--
-- Name: ix_crop_plantings_variety_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_crop_plantings_variety_id ON cropyield.crop_plantings USING btree (variety_id);


--
-- Name: ix_farms_farmer_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_farms_farmer_id ON cropyield.farms USING btree (farmer_id);


--
-- Name: ix_plots_district_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_plots_district_id ON cropyield.plots USING btree (district_id);


--
-- Name: ix_plots_farm_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_plots_farm_id ON cropyield.plots USING btree (farm_id);


--
-- Name: ix_production_cycles_plot_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_production_cycles_plot_id ON cropyield.production_cycles USING btree (plot_id);


--
-- Name: ix_production_cycles_season_id; Type: INDEX; Schema: cropyield; Owner: -
--

CREATE INDEX ix_production_cycles_season_id ON cropyield.production_cycles USING btree (season_id);


--
-- Name: crop_plantings trg_validate_crop_planting; Type: TRIGGER; Schema: cropyield; Owner: -
--

CREATE TRIGGER trg_validate_crop_planting BEFORE INSERT OR UPDATE ON cropyield.crop_plantings FOR EACH ROW EXECUTE FUNCTION cropyield.fn_validate_crop_planting();


--
-- Name: plots trg_validate_plot_area_change; Type: TRIGGER; Schema: cropyield; Owner: -
--

CREATE TRIGGER trg_validate_plot_area_change BEFORE UPDATE OF plot_area_ha ON cropyield.plots FOR EACH ROW EXECUTE FUNCTION cropyield.fn_validate_plot_area_change();


--
-- Name: production_cycles trg_validate_production_cycle; Type: TRIGGER; Schema: cropyield; Owner: -
--

CREATE TRIGGER trg_validate_production_cycle BEFORE INSERT OR UPDATE ON cropyield.production_cycles FOR EACH ROW EXECUTE FUNCTION cropyield.fn_validate_production_cycle();


--
-- Name: production_records trg_validate_production_record; Type: TRIGGER; Schema: cropyield; Owner: -
--

CREATE TRIGGER trg_validate_production_record BEFORE INSERT OR UPDATE ON cropyield.production_records FOR EACH ROW EXECUTE FUNCTION cropyield.fn_validate_production_record();


--
-- Name: crop_plantings fk_crop_plantings_cycle; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_plantings
    ADD CONSTRAINT fk_crop_plantings_cycle FOREIGN KEY (cycle_id) REFERENCES cropyield.production_cycles(cycle_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: crop_plantings fk_crop_plantings_variety; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_plantings
    ADD CONSTRAINT fk_crop_plantings_variety FOREIGN KEY (variety_id) REFERENCES cropyield.crop_varieties(variety_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: crop_varieties fk_crop_varieties_crop; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.crop_varieties
    ADD CONSTRAINT fk_crop_varieties_crop FOREIGN KEY (crop_id) REFERENCES cropyield.crops(crop_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: farms fk_farms_farmer; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.farms
    ADD CONSTRAINT fk_farms_farmer FOREIGN KEY (farmer_id) REFERENCES cropyield.farmers(farmer_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: legacy_record_crosswalk fk_legacy_crosswalk_planting; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.legacy_record_crosswalk
    ADD CONSTRAINT fk_legacy_crosswalk_planting FOREIGN KEY (planting_id) REFERENCES cropyield.crop_plantings(planting_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: plots fk_plots_district; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.plots
    ADD CONSTRAINT fk_plots_district FOREIGN KEY (district_id) REFERENCES cropyield.districts(district_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: plots fk_plots_farm; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.plots
    ADD CONSTRAINT fk_plots_farm FOREIGN KEY (farm_id) REFERENCES cropyield.farms(farm_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: production_cycles fk_production_cycles_plot; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_cycles
    ADD CONSTRAINT fk_production_cycles_plot FOREIGN KEY (plot_id) REFERENCES cropyield.plots(plot_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: production_cycles fk_production_cycles_season; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_cycles
    ADD CONSTRAINT fk_production_cycles_season FOREIGN KEY (season_id) REFERENCES cropyield.seasons(season_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: production_records fk_production_records_planting; Type: FK CONSTRAINT; Schema: cropyield; Owner: -
--

ALTER TABLE ONLY cropyield.production_records
    ADD CONSTRAINT fk_production_records_planting FOREIGN KEY (planting_id) REFERENCES cropyield.crop_plantings(planting_id) ON UPDATE RESTRICT ON DELETE RESTRICT;


--
-- Name: SCHEMA cropyield; Type: ACL; Schema: -; Owner: -
--

GRANT USAGE ON SCHEMA cropyield TO cropyield_app;


--
-- Name: FUNCTION fn_calculate_actual_yield(p_harvested_production_kg numeric, p_actual_harvested_area_ha numeric); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON FUNCTION cropyield.fn_calculate_actual_yield(p_harvested_production_kg numeric, p_actual_harvested_area_ha numeric) TO cropyield_app;


--
-- Name: FUNCTION fn_validate_crop_planting(); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON FUNCTION cropyield.fn_validate_crop_planting() TO cropyield_app;


--
-- Name: FUNCTION fn_validate_plot_area_change(); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON FUNCTION cropyield.fn_validate_plot_area_change() TO cropyield_app;


--
-- Name: FUNCTION fn_validate_production_cycle(); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON FUNCTION cropyield.fn_validate_production_cycle() TO cropyield_app;


--
-- Name: FUNCTION fn_validate_production_record(); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON FUNCTION cropyield.fn_validate_production_record() TO cropyield_app;


--
-- Name: PROCEDURE sp_record_harvest(IN p_planting_id bigint, IN p_harvest_date date, IN p_actual_harvested_area_ha numeric, IN p_harvested_production_kg numeric, IN p_production_notes text); Type: ACL; Schema: cropyield; Owner: -
--

GRANT ALL ON PROCEDURE cropyield.sp_record_harvest(IN p_planting_id bigint, IN p_harvest_date date, IN p_actual_harvested_area_ha numeric, IN p_harvested_production_kg numeric, IN p_production_notes text) TO cropyield_app;


--
-- Name: TABLE crop_plantings; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.crop_plantings TO cropyield_app;


--
-- Name: SEQUENCE crop_plantings_planting_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.crop_plantings_planting_id_seq TO cropyield_app;


--
-- Name: TABLE crop_varieties; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.crop_varieties TO cropyield_app;


--
-- Name: SEQUENCE crop_varieties_variety_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.crop_varieties_variety_id_seq TO cropyield_app;


--
-- Name: TABLE crops; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.crops TO cropyield_app;


--
-- Name: SEQUENCE crops_crop_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.crops_crop_id_seq TO cropyield_app;


--
-- Name: TABLE districts; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.districts TO cropyield_app;


--
-- Name: SEQUENCE districts_district_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.districts_district_id_seq TO cropyield_app;


--
-- Name: TABLE farmers; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.farmers TO cropyield_app;


--
-- Name: SEQUENCE farmers_farmer_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.farmers_farmer_id_seq TO cropyield_app;


--
-- Name: TABLE farms; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.farms TO cropyield_app;


--
-- Name: SEQUENCE farms_farm_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.farms_farm_id_seq TO cropyield_app;


--
-- Name: TABLE legacy_record_crosswalk; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT ON TABLE cropyield.legacy_record_crosswalk TO cropyield_app;


--
-- Name: TABLE plots; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.plots TO cropyield_app;


--
-- Name: SEQUENCE plots_plot_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.plots_plot_id_seq TO cropyield_app;


--
-- Name: TABLE production_cycles; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.production_cycles TO cropyield_app;


--
-- Name: SEQUENCE production_cycles_cycle_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.production_cycles_cycle_id_seq TO cropyield_app;


--
-- Name: TABLE production_records; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.production_records TO cropyield_app;


--
-- Name: SEQUENCE production_records_production_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.production_records_production_id_seq TO cropyield_app;


--
-- Name: TABLE seasons; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,INSERT,UPDATE ON TABLE cropyield.seasons TO cropyield_app;


--
-- Name: SEQUENCE seasons_season_id_seq; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT,USAGE ON SEQUENCE cropyield.seasons_season_id_seq TO cropyield_app;


--
-- Name: TABLE v_actual_yield_by_planting; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT ON TABLE cropyield.v_actual_yield_by_planting TO cropyield_app;


--
-- Name: TABLE v_crop_planting_status; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT ON TABLE cropyield.v_crop_planting_status TO cropyield_app;


--
-- Name: TABLE v_production_cycle_summary; Type: ACL; Schema: cropyield; Owner: -
--

GRANT SELECT ON TABLE cropyield.v_production_cycle_summary TO cropyield_app;


--
-- Name: DEFAULT PRIVILEGES FOR SEQUENCES; Type: DEFAULT ACL; Schema: cropyield; Owner: -
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA cropyield GRANT SELECT,USAGE ON SEQUENCES TO cropyield_app;


--
-- Name: DEFAULT PRIVILEGES FOR TABLES; Type: DEFAULT ACL; Schema: cropyield; Owner: -
--

ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA cropyield GRANT SELECT,INSERT,UPDATE ON TABLES TO cropyield_app;


--
-- PostgreSQL database dump complete
--

\unrestrict nkX70ETtFBVLnphSujj2ewVKdxDMZUHCSJjycO3gD2ablDJ7akdPZZ5Fnax4FIr


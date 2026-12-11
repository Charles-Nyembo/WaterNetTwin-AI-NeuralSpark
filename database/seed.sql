-- Données initiales du réseau simulé (alternative au seed automatique du backend au démarrage).
-- Généré par pg_dump depuis une base fraîchement initialisée ; à charger APRÈS schema.sql sur une base vide.
-- PostgreSQL database dump


-- Dumped from database version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)


-- Data for Name: network_nodes; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.network_nodes VALUES ('JA01', 'junction', 'A', 200, 1500, 38, 0, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JA02', 'junction', 'A', 600, 1500, 40, 0.8, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JA03', 'junction', 'A', 1000, 1500, 42, 1, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JA04', 'junction', 'A', 600, 1900, 44, 0.8, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JA05', 'junction', 'A', 600, 1100, 36, 0.8, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JA06', 'junction', 'A', 1000, 1900, 43, 0.9000000000000001, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB01', 'junction', 'B', 1400, 1700, 40, 1.2, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB02', 'junction', 'B', 1800, 1700, 38, 1.3000000000000003, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB03', 'junction', 'B', 2200, 1700, 36, 1.1, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB04', 'junction', 'B', 1400, 2050, 42, 1.2, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB05', 'junction', 'B', 1800, 2050, 40, 1.4, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB06', 'junction', 'B', 2200, 2050, 37, 1.2, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB07', 'junction', 'B', 1400, 2400, 44, 1, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB08', 'junction', 'B', 1800, 2400, 42, 1.3000000000000003, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB09', 'junction', 'B', 2200, 2400, 39, 1.1, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB10', 'junction', 'B', 1400, 2750, 46, 0.9000000000000001, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB11', 'junction', 'B', 1800, 2750, 44, 1, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB12', 'junction', 'B', 2200, 2750, 41, 0.9000000000000001, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB13', 'junction', 'B', 2600, 2400, 38, 0.8, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JB14', 'junction', 'B', 1000, 2750, 47, 0.7, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JC01', 'junction', 'C', 1400, 1300, 34, 2.2, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC02', 'junction', 'C', 1800, 1300, 32, 2.6000000000000005, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC03', 'junction', 'C', 2200, 1300, 30, 2, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC04', 'junction', 'C', 1400, 950, 33, 2.4, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC05', 'junction', 'C', 1800, 950, 31, 3, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC06', 'junction', 'C', 2200, 950, 29, 2.2, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC07', 'junction', 'C', 1400, 600, 32, 1.8000000000000003, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC08', 'junction', 'C', 1800, 600, 30, 2.1, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC09', 'junction', 'C', 2200, 600, 28, 1.6, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JC10', 'junction', 'C', 1000, 600, 34, 1.2, '{"demand_pattern": "COM"}');
INSERT INTO public.network_nodes VALUES ('JD01', 'junction', 'D', 2600, 950, 18, 0, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD02', 'junction', 'D', 3000, 950, 14, 0.9000000000000001, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD03', 'junction', 'D', 3400, 950, 10, 0.8, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD04', 'junction', 'D', 3000, 600, 12, 0.7, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD05', 'junction', 'D', 3000, 1300, 15, 0.8, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD06', 'junction', 'D', 3400, 600, 8, 0.6, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD07', 'junction', 'D', 3400, 1300, 11, 0.7, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('JD08', 'junction', 'D', 3800, 950, 6, 0.6, '{"demand_pattern": "RES"}');
INSERT INTO public.network_nodes VALUES ('R1', 'reservoir', 'A', 0, 1500, 35, 0, '{"head_m": 35.0}');
INSERT INTO public.network_nodes VALUES ('T1', 'tank', 'A', 600, 2250, 78, 0, '{"diameter_m": 18.0, "max_level_m": 8.0, "min_level_m": 0.5, "init_level_m": 4.0}');
INSERT INTO public.network_nodes VALUES ('T2', 'tank', 'C', 1000, 950, 74, 0, '{"diameter_m": 14.0, "max_level_m": 9.0, "min_level_m": 0.5, "init_level_m": 6.5}');


-- Data for Name: network_pipes; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.network_pipes VALUES ('PA01', 'pipe', 'JA01', 'JA02', 'A', 400, 400, 94.2, 'Acier', 1970, '{}');
INSERT INTO public.network_pipes VALUES ('PA02', 'pipe', 'JA02', 'JA03', 'A', 400, 350, 99.9, 'Acier', 1989, '{}');
INSERT INTO public.network_pipes VALUES ('PA03', 'pipe', 'JA02', 'JA04', 'A', 400, 250, 120, 'Fonte ductile', 2008, '{}');
INSERT INTO public.network_pipes VALUES ('PA04', 'pipe', 'JA02', 'JA05', 'A', 400, 250, 97.5, 'Acier', 1981, '{}');
INSERT INTO public.network_pipes VALUES ('PA05', 'pipe', 'JA04', 'JA06', 'A', 400, 200, 135, 'PVC', 2015, '{}');
INSERT INTO public.network_pipes VALUES ('PA06', 'pipe', 'JA03', 'JA06', 'A', 400, 250, 95.7, 'Acier', 1975, '{}');
INSERT INTO public.network_pipes VALUES ('PA07', 'pipe', 'JA04', 'T1', 'A', 350, 300, 95.7, 'Acier', 1975, '{}');
INSERT INTO public.network_pipes VALUES ('PAB1', 'pipe', 'JA06', 'JB04', 'B', 450, 250, 120, 'Fonte ductile', 2019, '{}');
INSERT INTO public.network_pipes VALUES ('PAB2', 'pipe', 'JA03', 'JB01', 'B', 450, 300, 120, 'Fonte ductile', 2006, '{}');
INSERT INTO public.network_pipes VALUES ('PAC1', 'pipe', 'JA05', 'T2', 'C', 450, 250, 120, 'Fonte ductile', 2012, '{}');
INSERT INTO public.network_pipes VALUES ('PAC2', 'pipe', 'T2', 'JC04', 'C', 400, 250, 135, 'PVC', 2013, '{}');
INSERT INTO public.network_pipes VALUES ('PAC3', 'pipe', 'JA03', 'JC01', 'C', 450, 250, 118.5, 'Fonte ductile', 2001, '{}');
INSERT INTO public.network_pipes VALUES ('PB01', 'pipe', 'JB01', 'JB02', 'B', 400, 200, 80.6, 'Fonte grise', 1958, '{}');
INSERT INTO public.network_pipes VALUES ('PB02', 'pipe', 'JB02', 'JB03', 'B', 400, 150, 99.2, 'Amiante-ciment', 1970, '{}');
INSERT INTO public.network_pipes VALUES ('PB03', 'pipe', 'JB04', 'JB05', 'B', 400, 200, 99.8, 'Amiante-ciment', 1972, '{}');
INSERT INTO public.network_pipes VALUES ('PB04', 'pipe', 'JB05', 'JB06', 'B', 400, 150, 84.8, 'Fonte grise', 1972, '{}');
INSERT INTO public.network_pipes VALUES ('PB05', 'pipe', 'JB07', 'JB08', 'B', 400, 150, 105.2, 'Amiante-ciment', 1990, '{}');
INSERT INTO public.network_pipes VALUES ('PB06', 'pipe', 'JB08', 'JB09', 'B', 400, 150, 82.4, 'Fonte grise', 1964, '{}');
INSERT INTO public.network_pipes VALUES ('PB07', 'pipe', 'JB10', 'JB11', 'B', 400, 150, 100.1, 'Amiante-ciment', 1973, '{}');
INSERT INTO public.network_pipes VALUES ('PB08', 'pipe', 'JB11', 'JB12', 'B', 400, 100, 83, 'Fonte grise', 1966, '{}');
INSERT INTO public.network_pipes VALUES ('PB09', 'pipe', 'JB01', 'JB04', 'B', 350, 200, 86.9, 'Fonte grise', 1979, '{}');
INSERT INTO public.network_pipes VALUES ('PB10', 'pipe', 'JB04', 'JB07', 'B', 350, 200, 135, 'PVC', 2019, '{}');
INSERT INTO public.network_pipes VALUES ('PB11', 'pipe', 'JB07', 'JB10', 'B', 350, 150, 133.2, 'PVC', 2000, '{}');
INSERT INTO public.network_pipes VALUES ('PB12', 'pipe', 'JB02', 'JB05', 'B', 350, 150, 117.3, 'Fonte ductile', 1997, '{}');
INSERT INTO public.network_pipes VALUES ('PB13', 'pipe', 'JB05', 'JB08', 'B', 350, 150, 102.2, 'Amiante-ciment', 1980, '{}');
INSERT INTO public.network_pipes VALUES ('PB14', 'pipe', 'JB08', 'JB11', 'B', 350, 150, 118.2, 'Fonte ductile', 2000, '{}');
INSERT INTO public.network_pipes VALUES ('PB15', 'pipe', 'JB03', 'JB06', 'B', 350, 150, 82.7, 'Fonte grise', 1965, '{}');
INSERT INTO public.network_pipes VALUES ('PB16', 'pipe', 'JB06', 'JB09', 'B', 350, 150, 85.1, 'Fonte grise', 1973, '{}');
INSERT INTO public.network_pipes VALUES ('PB17', 'pipe', 'JB09', 'JB12', 'B', 350, 100, 80.3, 'Fonte grise', 1957, '{}');
INSERT INTO public.network_pipes VALUES ('PB18', 'pipe', 'JB09', 'JB13', 'B', 400, 100, 85.1, 'Fonte grise', 1973, '{}');
INSERT INTO public.network_pipes VALUES ('PB19', 'pipe', 'JB10', 'JB14', 'B', 400, 100, 101.3, 'Amiante-ciment', 1977, '{}');
INSERT INTO public.network_pipes VALUES ('PB20', 'pipe', 'JA06', 'JB14', 'B', 900, 150, 84.2, 'Fonte grise', 1970, '{}');
INSERT INTO public.network_pipes VALUES ('PC01', 'pipe', 'JC01', 'JC02', 'C', 400, 250, 103.2, 'Acier', 2000, '{}');
INSERT INTO public.network_pipes VALUES ('PC02', 'pipe', 'JC02', 'JC03', 'C', 400, 200, 99.3, 'Acier', 1987, '{}');
INSERT INTO public.network_pipes VALUES ('PC03', 'pipe', 'JC04', 'JC05', 'C', 400, 250, 117.3, 'Fonte ductile', 1997, '{}');
INSERT INTO public.network_pipes VALUES ('PC04', 'pipe', 'JC05', 'JC06', 'C', 400, 200, 118.2, 'Fonte ductile', 2000, '{}');
INSERT INTO public.network_pipes VALUES ('PC05', 'pipe', 'JC07', 'JC08', 'C', 400, 150, 114, 'Fonte ductile', 1986, '{}');
INSERT INTO public.network_pipes VALUES ('PC06', 'pipe', 'JC08', 'JC09', 'C', 400, 150, 120, 'Fonte ductile', 2009, '{}');
INSERT INTO public.network_pipes VALUES ('PC07', 'pipe', 'JC01', 'JC04', 'C', 350, 200, 120, 'Fonte ductile', 2013, '{}');
INSERT INTO public.network_pipes VALUES ('PC08', 'pipe', 'JC04', 'JC07', 'C', 350, 200, 94.2, 'Acier', 1970, '{}');
INSERT INTO public.network_pipes VALUES ('PC09', 'pipe', 'JC02', 'JC05', 'C', 350, 200, 120, 'Fonte ductile', 2012, '{}');
INSERT INTO public.network_pipes VALUES ('PC10', 'pipe', 'JC05', 'JC08', 'C', 350, 150, 117, 'Fonte ductile', 1996, '{}');
INSERT INTO public.network_pipes VALUES ('PC11', 'pipe', 'JC03', 'JC06', 'C', 350, 200, 80.9, 'Fonte grise', 1959, '{}');
INSERT INTO public.network_pipes VALUES ('PC12', 'pipe', 'JC06', 'JC09', 'C', 350, 150, 135, 'PVC', 2020, '{}');
INSERT INTO public.network_pipes VALUES ('PC13', 'pipe', 'JC10', 'JC07', 'C', 400, 150, 81.5, 'Fonte grise', 1961, '{}');
INSERT INTO public.network_pipes VALUES ('PC14', 'pipe', 'JA05', 'JC10', 'C', 650, 150, 97.5, 'Acier', 1981, '{}');
INSERT INTO public.network_pipes VALUES ('PD01', 'pipe', 'JD01', 'JD02', 'D', 400, 200, 134.7, 'PVC', 2005, '{}');
INSERT INTO public.network_pipes VALUES ('PD02', 'pipe', 'JD02', 'JD03', 'D', 400, 150, 135, 'PVC', 2010, '{}');
INSERT INTO public.network_pipes VALUES ('PD03', 'pipe', 'JD02', 'JD04', 'D', 350, 100, 101.6, 'Amiante-ciment', 1978, '{}');
INSERT INTO public.network_pipes VALUES ('PD04', 'pipe', 'JD02', 'JD05', 'D', 350, 150, 120, 'Fonte ductile', 2019, '{}');
INSERT INTO public.network_pipes VALUES ('PD05', 'pipe', 'JD03', 'JD06', 'D', 350, 100, 99.8, 'Amiante-ciment', 1972, '{}');
INSERT INTO public.network_pipes VALUES ('PD06', 'pipe', 'JD05', 'JD07', 'D', 400, 100, 115.2, 'Fonte ductile', 1990, '{}');
INSERT INTO public.network_pipes VALUES ('PD07', 'pipe', 'JD03', 'JD08', 'D', 400, 100, 132, 'PVC', 1996, '{}');
INSERT INTO public.network_pipes VALUES ('PU1', 'pump', 'R1', 'JA01', 'A', NULL, NULL, NULL, NULL, NULL, '{"zone": "A", "schedule": "24/24", "curve_lps_m": [[0.0, 65.0], [25.0, 55.0], [45.0, 38.0]]}');
INSERT INTO public.network_pipes VALUES ('PU2', 'pump', 'R1', 'JA01', 'A', NULL, NULL, NULL, NULL, NULL, '{"zone": "A", "schedule": "06-10h, 16-21h", "curve_lps_m": [[0.0, 65.0], [25.0, 55.0], [45.0, 38.0]]}');
INSERT INTO public.network_pipes VALUES ('V-D1', 'valve', 'JC06', 'JD01', 'C', NULL, 200, NULL, NULL, NULL, '{"setting": 32.0, "valve_type": "PRV"}');
INSERT INTO public.network_pipes VALUES ('V-BC', 'valve', 'JB03', 'JC03', 'B', NULL, 150, NULL, NULL, NULL, '{"setting": 0.5, "valve_type": "TCV"}');


-- Data for Name: network_assets; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.network_assets VALUES ('JA01', 'junction', 'JA01', NULL, 'A', '{"nominal_pressure_m": 44.43}', '{"nominal_pressure_m": 44.43}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JA02', 'junction', 'JA02', NULL, 'A', '{"nominal_pressure_m": 42.12}', '{"nominal_pressure_m": 42.12}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JA03', 'junction', 'JA03', NULL, 'A', '{"nominal_pressure_m": 39.94}', '{"nominal_pressure_m": 39.94}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JA04', 'junction', 'JA04', NULL, 'A', '{"nominal_pressure_m": 38.02}', '{"nominal_pressure_m": 38.02}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JA05', 'junction', 'JA05', NULL, 'A', '{"nominal_pressure_m": 45.86}', '{"nominal_pressure_m": 45.86}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JA06', 'junction', 'JA06', NULL, 'A', '{"nominal_pressure_m": 38.91}', '{"nominal_pressure_m": 38.91}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB01', 'junction', 'JB01', NULL, 'B', '{"nominal_pressure_m": 41.9}', '{"nominal_pressure_m": 41.9}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB02', 'junction', 'JB02', NULL, 'B', '{"nominal_pressure_m": 43.75}', '{"nominal_pressure_m": 43.75}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB03', 'junction', 'JB03', NULL, 'B', '{"nominal_pressure_m": 45.58}', '{"nominal_pressure_m": 45.58}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB04', 'junction', 'JB04', NULL, 'B', '{"nominal_pressure_m": 39.84}', '{"nominal_pressure_m": 39.84}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB05', 'junction', 'JB05', NULL, 'B', '{"nominal_pressure_m": 41.74}', '{"nominal_pressure_m": 41.74}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB06', 'junction', 'JB06', NULL, 'B', '{"nominal_pressure_m": 44.61}', '{"nominal_pressure_m": 44.61}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB07', 'junction', 'JB07', NULL, 'B', '{"nominal_pressure_m": 37.78}', '{"nominal_pressure_m": 37.78}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB08', 'junction', 'JB08', NULL, 'B', '{"nominal_pressure_m": 39.7}', '{"nominal_pressure_m": 39.7}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB09', 'junction', 'JB09', NULL, 'B', '{"nominal_pressure_m": 42.6}', '{"nominal_pressure_m": 42.6}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB10', 'junction', 'JB10', NULL, 'B', '{"nominal_pressure_m": 35.75}', '{"nominal_pressure_m": 35.75}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB11', 'junction', 'JB11', NULL, 'B', '{"nominal_pressure_m": 37.7}', '{"nominal_pressure_m": 37.7}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB12', 'junction', 'JB12', NULL, 'B', '{"nominal_pressure_m": 40.58}', '{"nominal_pressure_m": 40.58}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB13', 'junction', 'JB13', NULL, 'B', '{"nominal_pressure_m": 43.43}', '{"nominal_pressure_m": 43.43}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JB14', 'junction', 'JB14', NULL, 'B', '{"nominal_pressure_m": 34.8}', '{"nominal_pressure_m": 34.8}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC01', 'junction', 'JC01', NULL, 'C', '{"nominal_pressure_m": 47.71}', '{"nominal_pressure_m": 47.71}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC02', 'junction', 'JC02', NULL, 'C', '{"nominal_pressure_m": 49.62}', '{"nominal_pressure_m": 49.62}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC03', 'junction', 'JC03', NULL, 'C', '{"nominal_pressure_m": 51.58}', '{"nominal_pressure_m": 51.58}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC04', 'junction', 'JC04', NULL, 'C', '{"nominal_pressure_m": 48.66}', '{"nominal_pressure_m": 48.66}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC05', 'junction', 'JC05', NULL, 'C', '{"nominal_pressure_m": 50.6}', '{"nominal_pressure_m": 50.6}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC06', 'junction', 'JC06', NULL, 'C', '{"nominal_pressure_m": 52.52}', '{"nominal_pressure_m": 52.52}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC07', 'junction', 'JC07', NULL, 'C', '{"nominal_pressure_m": 49.62}', '{"nominal_pressure_m": 49.62}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC08', 'junction', 'JC08', NULL, 'C', '{"nominal_pressure_m": 51.55}', '{"nominal_pressure_m": 51.55}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC09', 'junction', 'JC09', NULL, 'C', '{"nominal_pressure_m": 53.52}', '{"nominal_pressure_m": 53.52}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JC10', 'junction', 'JC10', NULL, 'C', '{"nominal_pressure_m": 47.66}', '{"nominal_pressure_m": 47.66}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD01', 'junction', 'JD01', NULL, 'D', '{"nominal_pressure_m": 32.0}', '{"nominal_pressure_m": 32.0}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD02', 'junction', 'JD02', NULL, 'D', '{"nominal_pressure_m": 35.93}', '{"nominal_pressure_m": 35.93}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD03', 'junction', 'JD03', NULL, 'D', '{"nominal_pressure_m": 39.87}', '{"nominal_pressure_m": 39.87}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD04', 'junction', 'JD04', NULL, 'D', '{"nominal_pressure_m": 37.84}', '{"nominal_pressure_m": 37.84}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD05', 'junction', 'JD05', NULL, 'D', '{"nominal_pressure_m": 34.89}', '{"nominal_pressure_m": 34.89}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD06', 'junction', 'JD06', NULL, 'D', '{"nominal_pressure_m": 41.81}', '{"nominal_pressure_m": 41.81}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD07', 'junction', 'JD07', NULL, 'D', '{"nominal_pressure_m": 38.82}', '{"nominal_pressure_m": 38.82}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('JD08', 'junction', 'JD08', NULL, 'D', '{"nominal_pressure_m": 43.83}', '{"nominal_pressure_m": 43.83}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('R1', 'reservoir', 'R1', NULL, 'A', '{"nominal_pressure_m": 0.0}', '{"nominal_pressure_m": 0.0}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('T1', 'tank', 'T1', NULL, 'A', '{"nominal_pressure_m": 4.03}', '{"nominal_pressure_m": 4.03}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('T2', 'tank', 'T2', NULL, 'C', '{"nominal_pressure_m": 7.73}', '{"nominal_pressure_m": 7.73}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA01', 'pipe', NULL, 'PA01', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA02', 'pipe', NULL, 'PA02', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA03', 'pipe', NULL, 'PA03', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA04', 'pipe', NULL, 'PA04', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA05', 'pipe', NULL, 'PA05', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA06', 'pipe', NULL, 'PA06', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PA07', 'pipe', NULL, 'PA07', 'A', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PAB1', 'pipe', NULL, 'PAB1', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PAB2', 'pipe', NULL, 'PAB2', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PAC1', 'pipe', NULL, 'PAC1', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PAC2', 'pipe', NULL, 'PAC2', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PAC3', 'pipe', NULL, 'PAC3', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB01', 'pipe', NULL, 'PB01', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB02', 'pipe', NULL, 'PB02', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB03', 'pipe', NULL, 'PB03', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB04', 'pipe', NULL, 'PB04', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB05', 'pipe', NULL, 'PB05', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB06', 'pipe', NULL, 'PB06', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB07', 'pipe', NULL, 'PB07', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB08', 'pipe', NULL, 'PB08', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB09', 'pipe', NULL, 'PB09', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB10', 'pipe', NULL, 'PB10', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB11', 'pipe', NULL, 'PB11', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB12', 'pipe', NULL, 'PB12', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB13', 'pipe', NULL, 'PB13', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB14', 'pipe', NULL, 'PB14', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB15', 'pipe', NULL, 'PB15', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB16', 'pipe', NULL, 'PB16', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB17', 'pipe', NULL, 'PB17', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB18', 'pipe', NULL, 'PB18', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB19', 'pipe', NULL, 'PB19', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PB20', 'pipe', NULL, 'PB20', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC01', 'pipe', NULL, 'PC01', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC02', 'pipe', NULL, 'PC02', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC03', 'pipe', NULL, 'PC03', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC04', 'pipe', NULL, 'PC04', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC05', 'pipe', NULL, 'PC05', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC06', 'pipe', NULL, 'PC06', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC07', 'pipe', NULL, 'PC07', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC08', 'pipe', NULL, 'PC08', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC09', 'pipe', NULL, 'PC09', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC10', 'pipe', NULL, 'PC10', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC11', 'pipe', NULL, 'PC11', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC12', 'pipe', NULL, 'PC12', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC13', 'pipe', NULL, 'PC13', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PC14', 'pipe', NULL, 'PC14', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD01', 'pipe', NULL, 'PD01', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD02', 'pipe', NULL, 'PD02', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD03', 'pipe', NULL, 'PD03', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD04', 'pipe', NULL, 'PD04', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD05', 'pipe', NULL, 'PD05', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD06', 'pipe', NULL, 'PD06', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PD07', 'pipe', NULL, 'PD07', 'D', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PU1', 'pump', NULL, 'PU1', 'A', '{"status": "on"}', '{"status": "on"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('PU2', 'pump', NULL, 'PU2', 'A', '{"status": "scheduled"}', '{"status": "scheduled"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('V-D1', 'valve', NULL, 'V-D1', 'C', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.network_assets VALUES ('V-BC', 'valve', NULL, 'V-BC', 'B', '{"status": "open"}', '{"status": "open"}', 'normal', NULL, NULL, 0, '2026-12-11 19:37:03.64493+00');


-- Data for Name: sensors; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.sensors VALUES ('S-P-JA03', 'JA03', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JA05', 'JA05', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JB02', 'JB02', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JB05', 'JB05', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JB08', 'JB08', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JB11', 'JB11', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JB13', 'JB13', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JC02', 'JC02', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JC05', 'JC05', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JC08', 'JC08', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JD03', 'JD03', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-P-JD07', 'JD07', 'pressure', 'm', 0.1, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-PU1', 'PU1', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-PU2', 'PU2', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-PA02', 'PA02', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-PAB2', 'PAB2', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-PAC3', 'PAC3', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-V-D1', 'V-D1', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-Q-V-BC', 'V-BC', 'flow', 'L/s', 0.2, 'ok');
INSERT INTO public.sensors VALUES ('S-L-T1', 'T1', 'level', 'm', 0.01, 'ok');
INSERT INTO public.sensors VALUES ('S-L-T2', 'T2', 'level', 'm', 0.01, 'ok');
INSERT INTO public.sensors VALUES ('S-S-PU1', 'PU1', 'pump_status', 'on/off', 0, 'ok');
INSERT INTO public.sensors VALUES ('S-S-PU2', 'PU2', 'pump_status', 'on/off', 0, 'ok');
INSERT INTO public.sensors VALUES ('S-V-V-D1', 'V-D1', 'valve_status', 'open/active/closed', 0, 'ok');
INSERT INTO public.sensors VALUES ('S-V-V-BC', 'V-BC', 'valve_status', 'open/active/closed', 0, 'ok');


-- Data for Name: simulation_scenarios; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.simulation_scenarios VALUES (1, 'Journée normale', 'normal', '{"mode": null, "name": "Journée normale", "seed": 1001, "extra": {}, "pipe_id": null, "start_h": null, "asset_id": null, "leak_lps": null, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "normal", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1001, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (2, 'Petite fuite (1,5 L/s) zone B', 'leak', '{"mode": null, "name": "Petite fuite (1,5 L/s) zone B", "seed": 1002, "extra": {}, "pipe_id": "PB13", "start_h": 6, "asset_id": null, "leak_lps": 1.5, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "leak", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1002, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (3, 'Fuite moyenne (4 L/s) zone B', 'leak', '{"mode": null, "name": "Fuite moyenne (4 L/s) zone B", "seed": 1003, "extra": {}, "pipe_id": "PB13", "start_h": 6, "asset_id": null, "leak_lps": 4.0, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "leak", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1003, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (4, 'Fuite importante (10 L/s) zone C', 'leak', '{"mode": null, "name": "Fuite importante (10 L/s) zone C", "seed": 1004, "extra": {}, "pipe_id": "PC10", "start_h": 8, "asset_id": null, "leak_lps": 10.0, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "leak", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1004, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (5, 'Fuite moyenne (4 L/s) périphérie D', 'leak', '{"mode": null, "name": "Fuite moyenne (4 L/s) périphérie D", "seed": 1005, "extra": {}, "pipe_id": "PD04", "start_h": 5, "asset_id": null, "leak_lps": 4.0, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "leak", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1005, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (6, 'Panne de la pompe PU1', 'pump_failure', '{"mode": null, "name": "Panne de la pompe PU1", "seed": 1006, "extra": {}, "pipe_id": null, "start_h": 9, "asset_id": "PU1", "leak_lps": null, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "pump_failure", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1006, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (7, 'PRV V-D1 bloqué ouvert', 'valve_malfunction', '{"mode": "stuck_open", "name": "PRV V-D1 bloqué ouvert", "seed": 1007, "extra": {}, "pipe_id": null, "start_h": 7, "asset_id": "V-D1", "leak_lps": null, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "valve_malfunction", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1007, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (8, 'Vanne V-BC bloquée fermée', 'valve_malfunction', '{"mode": "stuck_closed", "name": "Vanne V-BC bloquée fermée", "seed": 1008, "extra": {}, "pipe_id": null, "start_h": 7, "asset_id": "V-BC", "leak_lps": null, "magnitude": null, "sensor_id": null, "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "valve_malfunction", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1008, 24, true, '2026-12-11 19:37:03.64493+00');
INSERT INTO public.simulation_scenarios VALUES (9, 'Capteur S-P-JB05 biaisé', 'sensor_fault', '{"mode": "bias", "name": "Capteur S-P-JB05 biaisé", "seed": 1009, "extra": {}, "pipe_id": null, "start_h": 10, "asset_id": null, "leak_lps": null, "magnitude": 3.0, "sensor_id": "S-P-JB05", "duration_h": 24, "roughness_sd": 0.03, "scenario_type": "sensor_fault", "demand_node_sd": 0.05, "demand_time_sd": 0.03}', 1009, 24, true, '2026-12-11 19:37:03.64493+00');


-- Data for Name: twin_meta; Type: TABLE DATA; Schema: public; Owner: wnt

INSERT INTO public.twin_meta VALUES ('field', '{"active_leaks": [], "valve_faults": [], "pump_failures": [], "sensor_faults": []}');
INSERT INTO public.twin_meta VALUES ('config', '{"closed_links": [], "prv_offset_m": 0.0, "pu2_disabled": false}');


-- Name: simulation_scenarios_id_seq; Type: SEQUENCE SET; Schema: public; Owner: wnt



-- PostgreSQL database dump complete



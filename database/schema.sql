-- WaterNetTwin-AI : schéma PostgreSQL (généré depuis backend/app/models/models.py)
-- Régénérer : python database/export_schema.py

CREATE TABLE IF NOT EXISTS network_nodes (
	id VARCHAR(32) NOT NULL, 
	node_type VARCHAR(16) NOT NULL, 
	zone VARCHAR(4) NOT NULL, 
	x FLOAT NOT NULL, 
	y FLOAT NOT NULL, 
	elevation_m FLOAT NOT NULL, 
	base_demand_lps FLOAT NOT NULL, 
	attributes JSONB NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (node_type in ('junction','reservoir','tank'))
);

CREATE TABLE IF NOT EXISTS simulation_scenarios (
	id SERIAL NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	scenario_type VARCHAR(24) NOT NULL, 
	params JSONB NOT NULL, 
	seed INTEGER NOT NULL, 
	duration_h INTEGER NOT NULL, 
	is_template BOOLEAN NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (scenario_type in ('normal','leak','pump_failure','valve_malfunction','sensor_fault'))
);

CREATE TABLE IF NOT EXISTS twin_meta (
	key VARCHAR(40) NOT NULL, 
	value JSONB NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE IF NOT EXISTS network_pipes (
	id VARCHAR(32) NOT NULL, 
	link_type VARCHAR(16) NOT NULL, 
	start_node VARCHAR(32) NOT NULL, 
	end_node VARCHAR(32) NOT NULL, 
	zone VARCHAR(4) NOT NULL, 
	length_m FLOAT, 
	diameter_mm FLOAT, 
	roughness FLOAT, 
	material VARCHAR(32), 
	install_year INTEGER, 
	attributes JSONB NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (link_type in ('pipe','pump','valve')), 
	FOREIGN KEY(start_node) REFERENCES network_nodes (id), 
	FOREIGN KEY(end_node) REFERENCES network_nodes (id)
);

CREATE TABLE IF NOT EXISTS simulation_runs (
	id SERIAL NOT NULL, 
	scenario_id INTEGER NOT NULL, 
	purpose VARCHAR(24) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	twin_start TIMESTAMP WITH TIME ZONE NOT NULL, 
	twin_end TIMESTAMP WITH TIME ZONE NOT NULL, 
	field_state JSONB NOT NULL, 
	summary JSONB NOT NULL, 
	quality_report JSONB NOT NULL, 
	detection JSONB NOT NULL, 
	series JSONB NOT NULL, 
	error TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	finished_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CHECK (status in ('queued','running','completed','failed')), 
	FOREIGN KEY(scenario_id) REFERENCES simulation_scenarios (id)
);

CREATE TABLE IF NOT EXISTS anomalies (
	id SERIAL NOT NULL, 
	run_id INTEGER NOT NULL, 
	detected_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	anomaly_type VARCHAR(24) NOT NULL, 
	type_probabilities JSONB NOT NULL, 
	score FLOAT NOT NULL, 
	threshold FLOAT NOT NULL, 
	severity VARCHAR(12) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	assets JSONB NOT NULL, 
	evidence JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status in ('open','acknowledged','resolved','false_positive')), 
	CHECK (severity in ('low','medium','high','critical')), 
	FOREIGN KEY(run_id) REFERENCES simulation_runs (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS maintenance_risks (
	id SERIAL NOT NULL, 
	batch_id VARCHAR(40) NOT NULL, 
	computed_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	pipe_id VARCHAR(32) NOT NULL, 
	risk_score FLOAT NOT NULL, 
	risk_class VARCHAR(12) NOT NULL, 
	criticality FLOAT NOT NULL, 
	cost_usd FLOAT NOT NULL, 
	leak_probability FLOAT NOT NULL, 
	priority FLOAT NOT NULL, 
	rank INTEGER NOT NULL, 
	resource_status VARCHAR(32) NOT NULL, 
	rationale TEXT NOT NULL, 
	explanation JSONB NOT NULL, 
	model_name VARCHAR(32) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(pipe_id) REFERENCES network_pipes (id)
);

CREATE INDEX IF NOT EXISTS ix_maintenance_risks_batch_id ON maintenance_risks (batch_id);

CREATE TABLE IF NOT EXISTS network_assets (
	id VARCHAR(32) NOT NULL, 
	asset_type VARCHAR(16) NOT NULL, 
	node_id VARCHAR(32), 
	link_id VARCHAR(32), 
	zone VARCHAR(4) NOT NULL, 
	initial_state JSONB NOT NULL, 
	state JSONB NOT NULL, 
	operational_status VARCHAR(24) NOT NULL, 
	risk_score FLOAT, 
	risk_level VARCHAR(16), 
	version INTEGER NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CHECK ((node_id is null) <> (link_id is null)), 
	FOREIGN KEY(node_id) REFERENCES network_nodes (id), 
	FOREIGN KEY(link_id) REFERENCES network_pipes (id)
);

CREATE TABLE IF NOT EXISTS interventions (
	id SERIAL NOT NULL, 
	anomaly_id INTEGER, 
	asset_id VARCHAR(32) NOT NULL, 
	intervention_type VARCHAR(24) NOT NULL, 
	status VARCHAR(16) NOT NULL, 
	source VARCHAR(16) NOT NULL, 
	title VARCHAR(200) NOT NULL, 
	rationale TEXT, 
	priority FLOAT, 
	simulation JSONB NOT NULL, 
	verification JSONB NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	validated_at TIMESTAMP WITH TIME ZONE, 
	executed_at TIMESTAMP WITH TIME ZONE, 
	verified_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CHECK (status in ('proposed','accepted','rejected','executed','verified','not_confirmed')), 
	CHECK (intervention_type in ('inspection','repair','isolate','pressure_reduction','renewal','pump_repair','valve_repair','sensor_recalibration','none')), 
	FOREIGN KEY(anomaly_id) REFERENCES anomalies (id) ON DELETE SET NULL, 
	FOREIGN KEY(asset_id) REFERENCES network_assets (id)
);

CREATE TABLE IF NOT EXISTS leak_candidates (
	id SERIAL NOT NULL, 
	anomaly_id INTEGER NOT NULL, 
	rank INTEGER NOT NULL, 
	pipe_id VARCHAR(32) NOT NULL, 
	probability FLOAT NOT NULL, 
	score FLOAT NOT NULL, 
	estimated_leak_lps FLOAT NOT NULL, 
	in_credible_set BOOLEAN NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (anomaly_id, rank), 
	FOREIGN KEY(anomaly_id) REFERENCES anomalies (id) ON DELETE CASCADE, 
	FOREIGN KEY(pipe_id) REFERENCES network_pipes (id)
);

CREATE TABLE IF NOT EXISTS sensors (
	id VARCHAR(32) NOT NULL, 
	asset_id VARCHAR(32) NOT NULL, 
	measurement_type VARCHAR(16) NOT NULL, 
	unit VARCHAR(24) NOT NULL, 
	noise_sd FLOAT NOT NULL, 
	health VARCHAR(16) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (measurement_type in ('pressure','flow','level','pump_status','valve_status')), 
	FOREIGN KEY(asset_id) REFERENCES network_assets (id)
);

CREATE TABLE IF NOT EXISTS twin_events (
	id BIGSERIAL NOT NULL, 
	twin_time TIMESTAMP WITH TIME ZONE NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	event_type VARCHAR(40) NOT NULL, 
	asset_id VARCHAR(32), 
	run_id INTEGER, 
	source VARCHAR(24) NOT NULL, 
	payload JSONB NOT NULL, 
	state_before JSONB, 
	state_after JSONB, 
	PRIMARY KEY (id), 
	FOREIGN KEY(asset_id) REFERENCES network_assets (id), 
	FOREIGN KEY(run_id) REFERENCES simulation_runs (id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS ix_twin_events_asset_time ON twin_events (asset_id, twin_time);

CREATE TABLE IF NOT EXISTS operator_feedback (
	id SERIAL NOT NULL, 
	intervention_id INTEGER NOT NULL, 
	operator VARCHAR(80) NOT NULL, 
	decision VARCHAR(16) NOT NULL, 
	comment TEXT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (decision in ('accept','reject','comment','executed','verified')), 
	FOREIGN KEY(intervention_id) REFERENCES interventions (id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sensor_readings (
	id BIGSERIAL NOT NULL, 
	run_id INTEGER NOT NULL, 
	scenario_id INTEGER NOT NULL, 
	sensor_id VARCHAR(32) NOT NULL, 
	ts TIMESTAMP WITH TIME ZONE NOT NULL, 
	measurement_type VARCHAR(16) NOT NULL, 
	value FLOAT, 
	unit VARCHAR(24) NOT NULL, 
	quality_status VARCHAR(20) NOT NULL, 
	origin VARCHAR(12) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (run_id, sensor_id, ts, origin), 
	CHECK (origin in ('simulator','perturbed','synthetic')), 
	FOREIGN KEY(run_id) REFERENCES simulation_runs (id) ON DELETE CASCADE, 
	FOREIGN KEY(scenario_id) REFERENCES simulation_scenarios (id), 
	FOREIGN KEY(sensor_id) REFERENCES sensors (id)
);

CREATE INDEX IF NOT EXISTS ix_readings_sensor_ts ON sensor_readings (sensor_id, ts);

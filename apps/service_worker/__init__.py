"""Service worker: reads all Kafka topics as consumer group `service-cockpit` and keeps the
service cockpit's read model (service_event_log, service_inbox) in Postgres."""

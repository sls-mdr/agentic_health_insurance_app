\echo 'Alle Tabellen:'
\dt

\echo 'Adressänderungen von Max (P001), vom Bestand bis ins Cockpit:'
SELECT p.first_name || ' ' || p.last_name AS person,
       a.street                           AS current_street,
       h.id                               AS change_id,
       h.old_value ->> 'street'           AS before,
       h.new_value ->> 'street'           AS after,
       o.event_type                       AS event,
       o.published_at IS NOT NULL         AS published,
       i.status                           AS cockpit
FROM insured_person p
LEFT JOIN address a             ON a.person_id = p.id
                               AND a.kind = 'home'
                               AND a.valid_to IS NULL
LEFT JOIN master_data_history h ON h.person_id = p.id
                               AND h.field = 'address'
LEFT JOIN audit_outbox o        ON o.event_type = 'master_data.changed'
                               AND o.envelope -> 'payload' ->> 'change_id' = h.id
LEFT JOIN service_inbox i       ON i.event_id = o.event_id
WHERE p.id = 'P001'
ORDER BY h.changed_at;

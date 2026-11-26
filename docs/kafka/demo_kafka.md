# Kafka demo script (about 8 minutes)

Shows what Kafka adds to this project: the chat app only writes events, and a separate
service (the **service worker**) reads them and builds a work list for the insurer's service
team (the **service cockpit**). What to type is in German (the app's language); what to point
at is in English. The slides for the talk are linked in [`README.md`](README.md).

## Before the demo (5 min, once)

```bash
make up            # builds and starts everything, including service-worker and service-cockpit
make demo-check    # must say "2 passed": an event reaches the cockpit via Kafka, no model needed
make reset-demo    # empty demo data and topics, so the cockpit starts empty
```

Run `make demo-check` **before** `make reset-demo`. Its test events are marked
`demo-check` and never show up in the cockpit, but the reset also removes them from Kafka.

Open four tabs:

| Tab | URL |
|---|---|
| Chat | http://localhost:8501 |
| Service cockpit | http://localhost:8502 |
| Kafbat UI | http://localhost:8080 → cluster `kk` |
| A terminal in the repo | for `make worker-stop` / `make worker-start` |

Check: the cockpit shows "Keine offenen Rückrufe" and an empty live feed.

## 1. The problem (30 s)

- Kafbat UI → Topics: six topics, every step of the chat lands here.
- "Before today nobody read these events. Now a second, independent service does."

## 2. A callback request in the chat (2 min)

1. Chat tab: select **Erika Muster (care_relative)**.
2. Type: `Ich frage für meine Mutter. Sie braucht Hilfe beim Waschen, hat keinen Pflegegrad und
   lebt allein zu Hause. Was kann ich tun?`
3. If the assistant asks back, answer with the matching sentence:
   `Ich frage für meine Mutter.` / `Sie braucht Hilfe beim Waschen.` /
   `Sie hat keinen Pflegegrad.` / `Sie lebt allein zu Hause.`
4. Type: `Ja, ich hätte gern einen Rückruf zur Pflegeberatung.`
5. Click **Bestätigen** in the confirmation box → "Ihr Rückruf ist angefragt."

## 3. The service cockpit picks it up (1.5 min)

1. Switch to the cockpit tab. Within about 3 seconds a card appears under **Offene Rückrufe**:
   Erika Muster, phone number, topic, preferred time, contact point.
2. Point at the live feed on the right: the same chat, step by step, in plain German.
3. Point at the dark **TECHNIK** box: consumer group `service-cockpit`, number of log entries.
4. Say: "The event itself carries no name and no phone number. It only says *callback
   CB-… requested*. The cockpit looks up the file in the database with that ID."

## 4. The event in Kafbat UI (1.5 min)

1. Kafbat UI → Topics → `domain-events` → Messages → open the newest `callback.requested`.
2. Point at:
   - `summary`: "Rückruf angefragt · Anlaufstelle … · Wunschzeit …" – readable without
     knowing the code,
   - **Headers**: `event_type`, `use_case`, `actor_type`, `data_classification` – filterable,
   - `correlation_id` / `causation_id`: the chain back to `customer.message.received`.
3. Topics → `customer-interactions`: no message text in any event.

## 5. The worker is down – nothing is lost (2 min)

1. Terminal: `make worker-stop`.
2. Chat tab: type `Was ist ein Pflegegrad?` and wait for the answer.
3. Cockpit: the live feed does **not** change. The chat app keeps working.
4. Kafbat UI → Consumers → `service-cockpit`: **lag > 0** (about 6 messages waiting).
   Fallback if the page is slow:
   `docker exec kk-app-kafka-1 /opt/kafka/bin/kafka-consumer-groups.sh --bootstrap-server localhost:9092 --describe --group service-cockpit`
5. Terminal: `make worker-start`.
6. Within a few seconds the lag goes back to 0 and the missed events appear in the live feed.
7. Say: "Kafka kept the events. The worker continued where it had stopped. A direct call from
   the chat app to the cockpit would have failed or been lost."

## 6. Close the case (30 s)

1. Cockpit: click **Erledigt** on Erika Muster's card. It moves to **Erledigte Rückrufe**.

## If something goes wrong

| Symptom | Check |
|---|---|
| No card after confirming | `docker compose -f infra/compose/docker-compose.yml logs service-worker` should show `service_worker_event event_type=callback.requested`; `make demo-check` |
| Card says "Details werden geladen …" | The event arrived just before the database commit; it fills in on the next refresh (3 s) |
| Cockpit shows old entries | `make reset-demo` |
| The chat asks different follow-up questions | Answer them in the same spirit; only the confirmed callback matters for the demo |
| Model is slow or down | Steps 3–6 still work with a callback created earlier; `make demo-check` proves the Kafka path without a model |

The happy path is tested twice: `make demo-check` (Kafka and cockpit, no model) and
`uv run pytest -m e2e tests/end_to_end/test_service_cockpit_e2e.py` (the whole chat flow,
needs the OpenRouter key).

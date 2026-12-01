# Kafka in this project: a guide for colleagues

> **The database knows the current state. Kafka tells every service what happened.**

| What | Where |
|---|---|
| Talk script with live demo | [`../demo_script.md`](../demo_script.md) |
| PostgreSQL demo (ERM, tables, SELECT) | [`../postgres/demo_postgres.md`](../postgres/demo_postgres.md) |
| Slides (PDF) | [`Kafka im KK-Assistenten.pdf`](Kafka%20im%20KK-Assistenten.pdf) |
| Slides (source) | https://claude.ai/artifact/4LskURvzXATJumjwAwh9rE |
| Specification (chapter 6: Kafka, story 7: master data) | [specification](../krankenkassenapp_prototyp_gesamtspezifikation_v2.md) |
| Plan and decisions for Phase 2 | [plan](../superpowers/plans/2026-12-01-phase2-kafka-datenaenderung.md) |
| Design of the service cockpit (November; its direct publishing is replaced by the outbox) | [design](../superpowers/specs/2026-11-17-kafka-service-cockpit-design.md) |

## Kafka in five terms

| Term | Meaning | In this project |
|---|---|---|
| **Event** | A fact that has happened; it is never changed | `master_data.changed` |
| **Topic** | A named log of events | six topics, for example `domain-events` |
| **Offset** | The position of an event in the log | reading does not delete the event |
| **Consumer group** | Readers that share one job and one position | `service-cockpit` |
| **Lag** | How many events a group has not processed yet | `make kafka-lag` |

## 1. One address change, step by step

```mermaid
sequenceDiagram
    actor P as Max
    participant C as Chat app
    participant DB as PostgreSQL
    participant O as outbox-worker
    participant K as Kafka
    participant W as service-worker
    participant S as Service cockpit

    P->>C: "Ich bin umgezogen …"
    C->>P: before and after, please confirm
    P->>C: Bestätigen
    rect rgb(225, 236, 250)
        Note over C,DB: one transaction
        C->>DB: new address + history entry + outbox events
    end
    C->>P: "Ihre Änderung ist gespeichert"
    O->>DB: read the oldest waiting event
    O->>K: publish it (domain-events)
    O->>DB: mark it as published
    W->>K: read as group service-cockpit
    W->>DB: write work item and event log
    W->>K: then commit the offset
    S->>DB: look up before and after by change_id
```

The API never talks to Kafka. **All** its events go through the outbox, in the order in which
they were written, not only those that change data. So a Kafka outage neither slows down the
chat nor cuts off the start of the trail.

## 2. The patterns we use

| Pattern | Problem it solves | Code | Demo |
|---|---|---|---|
| **Transactional outbox** | The database and Kafka share no transaction: one could succeed without the other | [`outbox.py`](../../packages/data_access/outbox.py), [`outbox_worker`](../../apps/outbox_worker/worker.py) | 2, 6 |
| **Idempotent action** (`idempotency_key`) | A repeated confirmation must not change data twice | [`confirmed_write.py`](../../packages/agent_graphs/tools/confirmed_write.py) | – |
| **Idempotent reader** (`event_id`) | Kafka may deliver an event more than once | `ServiceRepository.record` in [`service_repository.py`](../../packages/data_access/service_repository.py) | 6 |
| **Consumer group, offset committed after the database** | A reader must not lose events when it crashes | [`service_worker`](../../apps/service_worker/worker.py) | 5 |
| **Causal chain** (`correlation_id`, `causation_id`) | What triggered this change? | [`context.py`](../../packages/event_contracts/context.py) | 3, 4 |
| **Reference instead of personal data** (`change_id`) | Addresses do not belong in a log with many readers | [`master_data.py`](../../packages/agent_graphs/tools/master_data.py) | 4 |
| **Read model** | The cockpit needs its own work list, independent of the chat | `service_inbox`, `service_event_log` | 3 |
| **Replay** | A new service also needs earlier events (as long as Kafka keeps them) | `make kafka-replay` | 7 |

Delivery is **at least once**, not exactly once. Duplicates are possible; `event_id` and
`idempotency_key` make them harmless.

## 3. A real event

From the rehearsal on 1 December 2026 (shortened, fictional data):

```json
{
  "event_id": "8bbad6a8960441fda0a549e8872eb8b8",
  "event_type": "master_data.changed",
  "occurred_at": "2026-12-01T17:18:12.244775Z",
  "correlation_id": "6ad01018577f44229fffee7193f0f930",
  "causation_id": "144bf70322c04a6b859a2f0d8fed577b",
  "insured_person_id": "P001",
  "data_classification": "personal",
  "payload": {
    "field": "address",
    "change_id": "MD-4e2f0cdfe5",
    "changed_parts": ["city", "postal_code", "street"]
  },
  "summary": "Stammdaten geändert: Adresse · Vorgang MD-4e2f0cdfe5"
}
```

- Key: `conversation_id`. Headers: `event_type`, `actor_type`, `data_classification`. There is
  also a `use_case` header, but the chat does not fill it yet, so it is missing here.
- The specification asks for the values before and after in the trail. They are stored in
  `master_data_history`, and the cockpit finds them by `change_id`. Kafka never receives them.

## 4. What happens when something is down?

| Down | Keeps working | Waits | Afterwards |
|---|---|---|---|
| **Kafka** | Chat, including confirmed changes; the cockpit shows what it already has | Events wait in the outbox | `outbox-worker` publishes them in order. After a long outage `service-worker` may restart once (Docker does this) and then catches up |
| **outbox-worker** | Chat, Kafka and all readers | Events wait in the outbox | It continues with the oldest event |
| **service-worker** | Chat, outbox and Kafka | Events wait in Kafka (lag) | It continues from its last offset |
| **Service cockpit** | Everything else | Nothing; only the view is missing | It shows the current work list |
| **API** | Workers and cockpit | New chat messages are not possible | A confirmation that was not saved changed nothing |
| **PostgreSQL** | Kafka and Kafbat UI | Chat, cockpit and both workers cannot work | Workers restart and catch up. The outbox does **not** help here |

Tested with Kafka paused for 100 seconds, which is longer than aiokafka's request timeout of
40 seconds (`tests/integration/test_long_kafka_outage.py`).

Kafka's log is in the Docker volume `kafkadata`, so it survives when the container is recreated
(`make down` and `make up`). It does not survive if the volume is deleted.

Catching up only works while Kafka still keeps the events. We set no retention, so Kafka's
default of seven days applies.

## 5. How we can use Kafka

**Works today**

| Event | Reader | Benefit |
|---|---|---|
| `master_data.changed` | Service cockpit | The service team sees changes with before, after and trail |
| `callback.requested`, `security.*`, `document.saved` | Service cockpit | One work list, independent of the chat |
| All events | Event log and Kafbat UI | Every change can be traced back to the message that caused it |

**Ideas – not implemented**

| Event | Possible reader | Possible benefit |
|---|---|---|
| `master_data.changed` (address) | Card service | Check whether a new health card has to be sent |
| `master_data.changed` | CRM sync | Other systems are told about a change instead of asking for it |
| `master_data.changed`, `security.*` | Fraud detection | Spot unusual patterns; needs a clear legal basis and a human decision |
| `intent.*`, `tool.execution.*`, `model.usage.recorded` | Metrics | Demand, errors and costs without querying the chat database |

Each idea would get its **own consumer group**; the chat would not change. A reader that needs
the values must be allowed to look them up by `change_id`.

**Question for the team:** which events in our systems matter to more than one service?

### When Kafka is the wrong choice

- You need the answer right away: call the API directly.
- There is only one reader and no need for replay: a table or a simple queue is often enough.
- You only need the current state: ask the database.
- Nobody can operate it: Kafka has to be monitored, secured and updated.

## 6. Add your own

**A new event**

1. Name a business fact in the past tense, such as `master_data.changed`, not a command.
2. Assign its topic in [`topics.py`](../../packages/event_contracts/topics.py).
3. Check that the key (`conversation_id`) gives the order your readers need.
4. Put IDs, counts and status codes in the payload, **no personal data**.
5. Add a German sentence in [`summaries.py`](../../packages/event_contracts/summaries.py), using
   only fields from `SAFE_FIELDS`.
6. If the event belongs to a change, return it as a `WriteEvent` from `confirmed_write`, so
   both are saved together. Send all other events with `emit`.
7. Test that they are saved and rolled back together, and that no personal data gets out.

**A new reader**

1. Choose your own `group_id`. Never reuse `service-cockpit`, or both services would share
   the events between them.
2. Set `auto_offset_reset="earliest"` and `enable_auto_commit=False`.
3. Store the `event_id` in the same transaction as your result, and skip known IDs.
4. Commit the offset only **after** your processing has succeeded.
5. Skip events that you do not need, and decide what happens to invalid ones.
6. Ignore test traffic (`source_service = "demo-check"`).

[`service_worker/worker.py`](../../apps/service_worker/worker.py) is a short working example.

## 7. What is still missing for production

- **Availability:** one broker, one partition per topic and no replication. If the broker's
  storage is lost, events that were already published are gone from Kafka.
- **Security:** no encryption, no access rules, and no login for Kafka, Kafbat UI or the
  cockpit.
- **Privacy:** Kafka and the outbox contain the person ID, which is a pseudonym and needs
  protection too. There are no retention or deletion rules. Published outbox rows stay until
  `make reset-demo`.
- **Schemas:** Pydantic models define the contract; there is no schema registry.
- **Broken events:** `dead-letter-events` is unused. The service worker logs and skips invalid
  messages. If Kafka permanently rejects an event, **it blocks all later events in the outbox**.
- **Scaling:** there must be exactly one `outbox-worker`. Order is kept per conversation, not
  across all conversations of a person.
- **Monitoring:** lag and waiting outbox events are visible, but nothing raises an alarm.
- **No way back:** "Erledigt" in the cockpit is not published as an event.

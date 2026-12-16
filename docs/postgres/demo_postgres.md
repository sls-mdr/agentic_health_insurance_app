# PostgreSQL demo (about 3 minutes)

An optional addition to the [Kafka demo](../demo_script.md). As there, stage directions are in
English, and what you **say** is in German. All data is fictional.

> **Kernaussage: „Kafka erzählt, was passiert ist. In PostgreSQL steht, was jetzt gilt und wie es
> vorher war.“**

## 1. Show the tables (1 min)

**Do:** show the [data model](#data-model-erm).

**Say:** „In der Mitte steht die versicherte Person. Links und rechts hängen ihre Fachdaten. Für
Kafka sind drei Tabellen wichtig: die Historie, die Outbox und die Arbeitsliste vom Cockpit.“

**Point at:** solid lines are foreign keys, so PostgreSQL checks them. Dotted lines are shared
IDs without a foreign key. The cockpit tables are filled from Kafka, so they do not depend on
the chat's tables.

## 2. Run the SELECT (2 min)

**Do:**
1. Run `make db-demo`. It lists all 21 tables and runs the SELECT in [`demo.sql`](demo.sql).
   Right after `make reset-demo`, Max has one row without a change.
2. Change the address as in [section 2 of the Kafka demo](../demo_script.md#2-change-an-address-3-min).
   If you have already done that, continue with step 3.
3. Run `make db-demo` again. Each change is now one row.

The result after the change to Rosenweg 8 (the `change_id` is different every time):

```text
    person    | current_street |   change_id   |     before     |   after    |        event        | published | cockpit
--------------+----------------+---------------+----------------+------------+---------------------+-----------+---------
 Max Beispiel | Rosenweg 8     | MD-4e2f0cdfe5 | Lindenstraße 4 | Rosenweg 8 | master_data.changed | t         | open
```

**Point at**, from left to right:

| Columns | Table | Meaning |
|---|---|---|
| `person` | `insured_person` | Who is it? |
| `current_street` | `address` | The address that is valid now (`valid_to IS NULL`) |
| `change_id`, `before`, `after` | `master_data_history` | What changed? |
| `event`, `published` | `audit_outbox` | Which event was stored, and has it been sent to Kafka? (`t` = yes, `f` = no) |
| `cockpit` | `service_inbox` | Has it reached the service team? (`open` or `done`; empty = not yet) |

**Say:** „Ein SELECT zeigt den ganzen Weg: die Person, die alte und die neue Adresse, das Ereignis
in der Outbox und die Karte im Cockpit. Die Adresse steht nur in der Datenbank. Das Ereignis
enthält nur die Vorgangsnummer, und damit finden wir hier die Werte.“

**With section 6 of the Kafka demo:** run `make db-demo` while Kafka is paused. The newest row
shows `published = f` and an empty `cockpit` column. After `make kafka-resume`, it changes to
`t` and `open` as soon as the workers have caught up.

**If it fails:** `make db-demo` needs a running PostgreSQL container (`make up`), but no Kafka
and no model. Otherwise, show the example above.

`make db-demo` uses a read-only session, so a write in `demo.sql` would be rejected. This
protects against mistakes; it does not replace a database user with limited rights.

## Optional: open psql in the container and type your own queries

Run the commands in the project's root folder. PostgreSQL must be running (`make up`).

**1. Open `psql` in the PostgreSQL container** (the session is read-only by default):

```bash
docker compose -f infra/compose/docker-compose.yml --env-file .env exec \
  -e PGOPTIONS='-c default_transaction_read_only=on' postgres psql -U kk -d kk
```

**2. Look around and run a SELECT.** Paste each block **on its own** and press Enter after it.
If you paste them together, `psql` may read the SELECT as part of `\d address` and not run it
(`extra argument "SELECT" ignored`).

List all tables:

```text
\dt
```

Show how `address` is built:

```text
\d address
```

Show Max's addresses:

```sql
SELECT street, city, valid_from, valid_to
FROM address
WHERE person_id = 'P001'
ORDER BY valid_from, valid_to;
```

Commands that start with `\` need no semicolon. A SELECT can span several lines and **only runs
after the `;`**. If the prompt shows `kk-#` instead of `kk=#`, your input is not finished: type
`;` and press Enter, or cancel it with Ctrl+C.

| Command | Meaning |
|---|---|
| `\dt` | List all tables |
| `\d address` | Show the columns, indexes and foreign keys of `address` |
| `q` | Close a long result that is shown page by page |
| `\q` | Leave `psql` and the container; the container keeps running |

After an address change, the SELECT also shows the old address, which now has an end date in
`valid_to`. In the current address, `valid_to` is empty.

`demo.sql` is not in the container. Run it with `make db-demo` from the project's root folder,
or copy its SELECT into `psql`.

## Data model (ERM)

The ERM shows all 16 application tables. Tables that matter for the SELECT list their most
important columns, the others only their keys. `PK` is the primary key, `FK` a foreign key and
`UK` a unique value.

```mermaid
erDiagram
    insured_person ||--o{ address : "lives at"
    insured_person ||--o{ master_data_history : "has changes"
    insured_person ||--o{ family_relation : "person_id"
    insured_person ||--o{ family_relation : "related_person_id"
    insured_person ||--o{ treatment : "receives"
    insured_person ||--o{ benefit_record : "uses"
    insured_person ||--o{ document : "owns"
    insured_person ||--o{ case : "has"
    insured_person ||--o{ callback_request : "requests"
    insured_person ||--o{ conversation : "chats in"
    treatment ||--o{ diagnosis : "leads to"
    treatment |o--o{ benefit_record : "may cause"
    document |o--o{ case : "may belong to"
    contact_point ||--o{ callback_request : "calls back"
    conversation ||--o{ message : "contains"

    master_data_history |o..o{ audit_outbox : "change_id in the event"
    audit_outbox |o..o| service_event_log : "event_id, through Kafka"
    service_event_log ||..o| service_inbox : "event_id"
    master_data_history |o..o| service_inbox : "ref_id = change_id"
    callback_request |o..o| service_inbox : "ref_id = callback_id"
    document |o..o| service_inbox : "ref_id = document_id"

    insured_person {
        text id PK
        text first_name
        text last_name
        text gender_entry
        text insurance_status
    }
    address {
        text id PK
        text person_id FK
        text kind
        text street
        text postal_code
        text city
        date valid_from
        date valid_to
    }
    master_data_history {
        text id PK "the change_id"
        text person_id FK
        text field
        jsonb old_value
        jsonb new_value
        timestamptz changed_at
        text idempotency_key UK
    }
    audit_outbox {
        bigint id PK "send order"
        text event_id UK
        text event_type
        jsonb envelope "the whole event"
        timestamptz published_at "empty = waiting"
    }
    service_event_log {
        text event_id PK
        text event_type
        text topic
        text correlation_id
        text causation_id
    }
    service_inbox {
        text event_id PK
        text kind
        text ref_id
        text status
    }
    family_relation {
        int id PK
        text person_id FK
        text related_person_id FK
    }
    treatment {
        text id PK
        text person_id FK
    }
    diagnosis {
        text id PK
        text treatment_id FK
    }
    benefit_record {
        text id PK
        text person_id FK
        text treatment_id FK
    }
    document {
        text id PK
        text person_id FK
    }
    case {
        text id PK
        text person_id FK
        text document_id FK
    }
    contact_point {
        text id PK
    }
    callback_request {
        text id PK
        text person_id FK
        text contact_point_id FK
    }
    conversation {
        text id PK
        text person_id FK
    }
    message {
        int id PK
        text conversation_id FK
    }
```

## What each table is for

**Person and master data**

| Table | Content |
|---|---|
| `insured_person` | The insured people, including gender entry and insurance status |
| `address` | Addresses with their validity. A change does not overwrite the old row: it gets an end date (`valid_to`), and a new row is added |
| `master_data_history` | The values before and after every change; `id` is the `change_id` in the Kafka event |
| `family_relation` | Who is related to whom; it refers to `insured_person` twice |

**Benefits, documents and service**

| Table | Content |
|---|---|
| `treatment` | Treatments with date and provider |
| `diagnosis` | ICD-10 diagnoses for a treatment |
| `benefit_record` | Benefits with category and cost, sometimes linked to a treatment |
| `document` | Notices and saved drafts, such as objections |
| `case` | Cases and their status, sometimes linked to a document |
| `contact_point` | Contact points by region |
| `callback_request` | Requested callbacks for a person and a contact point |

**Chat**

| Table | Content |
|---|---|
| `conversation` | One chat session of a person |
| `message` | The messages in a conversation |

**Kafka and cockpit**

| Table | Content |
|---|---|
| `audit_outbox` | Events waiting to be sent to Kafka, and events already sent. It is written in the same transaction as the change |
| `service_event_log` | Every event that `service-worker` has read from Kafka. The unique `event_id` filters out duplicates |
| `service_inbox` | The cockpit's work list. `ref_id` points to the change, callback or document; it is empty for security hints |

**Technical tables (not in the ERM)**

| Table | Content |
|---|---|
| `checkpoints`, `checkpoint_blobs`, `checkpoint_writes` | Saved LangGraph state, for example while a chat waits for a confirmation |
| `checkpoint_migrations` | Version of LangGraph's own tables |
| `alembic_version` | Version of our database schema |

The models are in [`models.py`](../../packages/data_access/models.py), the migrations in
[`infra/migrations`](../../infra/migrations/versions).

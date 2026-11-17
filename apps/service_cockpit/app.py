"""Service cockpit for the service team. Run: streamlit run apps/service_cockpit/app.py

Everything shown here comes from Kafka events, read by the service worker (consumer group
`service-cockpit`) into service_inbox and service_event_log. Personal data is looked up only
for callbacks (via the callback_id in the event) and for crisis hints.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

import streamlit as st

from service_cockpit.data import CockpitData, DbCockpitData, InboxItem
from streamlit_ui.theme import inject_styles

GROUP_ID = "service-cockpit"
LOCAL = ZoneInfo("Europe/Berlin")
TIMES = {"morning": "vormittags", "afternoon": "nachmittags", "any": "egal"}
MARKDOWN_CHARS = set("\\`*_{}[]()#+-.!|<>~")


def _md(text: str | None) -> str:
    """Escape text that came from the chat (e.g. the callback topic) for st.markdown."""
    return "".join(f"\\{c}" if c in MARKDOWN_CHARS else c for c in (text or ""))


def get_data() -> CockpitData:
    return DbCockpitData()


def _time(dt: datetime | None) -> str:
    return dt.astimezone(LOCAL).strftime("%d.%m. %H:%M:%S") if dt else "–"


def _callback_card(data: CockpitData, entry: InboxItem) -> None:
    with st.container(border=True, key=f"callback-{entry.event_id}"):
        details = data.callback_details(entry.ref_id) if entry.ref_id else None
        if details is None:
            st.markdown(f"**Rückruf** · Details werden geladen …  \n{entry.title}")
        else:
            time = TIMES.get(details.preferred_time or "any", details.preferred_time)
            st.markdown(
                f"**{_md(details.name)}** · Telefon {_md(details.phone)}  \n"
                f"Thema: {_md(details.topic)}  \n"
                f"Wunschzeit: {_md(time)} · Anlaufstelle: {_md(details.contact_point)}")
        st.caption(f"Angefragt {_time(entry.occurred_at)} · Gespräch {entry.conversation_id}")
        st.button("Erledigt", key=f"done-{entry.event_id}", type="primary",
                  on_click=data.mark_done, args=(entry.event_id,))


def _callbacks(data: CockpitData) -> None:
    st.subheader("Offene Rückrufe")
    open_items = data.inbox("callback")
    if not open_items:
        st.markdown("Keine offenen Rückrufe.")
    for entry in open_items:
        _callback_card(data, entry)
    done = data.inbox("callback", "done")
    if done:
        with st.expander(f"Erledigte Rückrufe ({len(done)})"):
            for entry in done:
                st.markdown(f"{_time(entry.done_at)} · {entry.title}")


def _security(data: CockpitData) -> None:
    st.subheader("Sicherheits-Hinweise")
    items = data.inbox("security")
    if not items:
        st.markdown("Keine Sicherheits-Hinweise.")
    for entry in items:
        line = f"**{entry.title}** · {_time(entry.occurred_at)}"
        contact = (data.person_contact(entry.insured_person_id)
                   if entry.event_type == "security.crisis.detected"
                   and entry.insured_person_id else None)
        if contact is not None:  # only a crisis names the person, so someone can help
            line += f"  \n{_md(contact.name)} · Telefon {_md(contact.phone) or '–'}"
        else:
            line += f"  \nGespräch `{entry.conversation_id}`"
        st.markdown(line)


def _objections(data: CockpitData) -> None:
    st.subheader("Widerspruchs-Entwürfe")
    items = data.inbox("objection")
    if not items:
        st.markdown("Keine neuen Entwürfe.")
    for entry in items:
        st.markdown(f"**{entry.title}** · {_time(entry.occurred_at)}")


def _feed(data: CockpitData) -> None:
    st.subheader("Live-Lagebild")
    log = data.recent_log(30)
    if not log:
        st.markdown("Noch keine Ereignisse.")
    for e in log:
        st.markdown(f"`{_time(e.occurred_at)}` **{e.topic}** · {e.summary or e.event_type}")


def _tech(data: CockpitData) -> None:
    stats = data.stats()
    with st.container(key="tech-cockpit"):
        st.markdown(
            f"Consumer-Group `{GROUP_ID}` liest alle 6 Topics  \n"
            f"Einträge im Protokoll: {stats.log_entries} · "
            f"letztes Ereignis: {_time(stats.last_occurred_at)}")


@st.fragment(run_every=3)
def live() -> None:
    data = get_data()
    stats = data.stats()
    a, b, c = st.columns(3)
    a.metric("Offene Rückrufe", stats.open_callbacks)
    b.metric("Sicherheits-Hinweise", stats.security)
    c.metric("Widerspruchs-Entwürfe", stats.objections)
    left, right = st.columns([3, 2], gap="large")
    with left:
        _callbacks(data)
        _security(data)
        _objections(data)
    with right:
        _feed(data)
        _tech(data)


def main() -> None:
    st.set_page_config(page_title="Service-Cockpit", page_icon=":material/support_agent:",
                       layout="wide")
    inject_styles()
    st.title("Service-Cockpit")
    st.caption("Arbeitsliste aus Kafka-Events · aktualisiert sich alle 3 Sekunden")
    live()


if __name__ == "__main__":
    # Look functions up on the importable module so tests can patch get_data.
    import service_cockpit.app as module

    module.main()

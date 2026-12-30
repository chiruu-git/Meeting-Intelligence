import { useEffect, useState } from "react";
import { getCalendarEvent } from "../lib/api";

export function previewCalendarEvent(provider, eventId) {
  window.dispatchEvent(new CustomEvent("amip:calendar-preview", { detail: { provider, eventId } }));
}

function formatEventTime(value) {
  if (!value) return "Not available";
  const raw = typeof value === "string" ? value : value.dateTime || value.date;
  if (!raw) return "Not available";
  const normalized = typeof value === "object" && value.timeZone === "UTC" && raw.includes("T") && !/[Z+-]\d{0,2}:?\d{0,2}$/.test(raw)
    ? `${raw}Z` : raw;
  const date = new Date(normalized);
  return Number.isNaN(date.valueOf()) ? raw : new Intl.DateTimeFormat(undefined, {
    dateStyle: "medium", ...(raw.includes("T") ? { timeStyle: "short" } : {}),
  }).format(date);
}

export default function CalendarEventPreview() {
  const [request, setRequest] = useState(null);
  const [event, setEvent] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    function open(e) { setEvent(null); setError(""); setRequest({ ...e.detail }); }
    function key(e) { if (e.key === "Escape") setRequest(null); }
    window.addEventListener("amip:calendar-preview", open);
    window.addEventListener("keydown", key);
    return () => { window.removeEventListener("amip:calendar-preview", open); window.removeEventListener("keydown", key); };
  }, []);

  useEffect(() => {
    if (!request) return;
    let active = true;
    getCalendarEvent(request.provider, request.eventId).then((result) => {
      if (active) setEvent(result);
    }).catch((err) => { if (active) setError(err.message || "Could not load the calendar event."); });
    return () => { active = false; };
  }, [request]);

  if (!request) return null;
  const outlook = request.provider === "microsoft";
  return <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/45 p-4" onClick={() => setRequest(null)}>
    <section role="dialog" aria-modal="true" aria-label="Calendar event details" onClick={(e) => e.stopPropagation()} className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
      <div className="flex items-start justify-between gap-4"><div><p className="text-xs font-semibold uppercase tracking-wide text-indigo-600">{outlook ? "Outlook" : "Google"} Calendar</p><h2 className="mt-1 text-xl font-bold text-slate-900">Event details</h2></div><button type="button" onClick={() => setRequest(null)} className="rounded-lg px-3 py-1 text-slate-600 hover:bg-slate-100" aria-label="Close event details">×</button></div>
      {error ? <p role="alert" className="mt-4 text-sm text-rose-700">{error}</p> : !event ? <p className="mt-4 text-sm text-slate-500">Loading event…</p> : <>
        <p className="mt-5 font-semibold text-slate-900">{event.subject}</p>
        <p className="mt-2 text-sm text-slate-600">Starts: {formatEventTime(event.start)}</p>
        <p className="mt-1 text-sm text-slate-600">Ends: {formatEventTime(event.end)}</p>
        {event.location && <p className="mt-1 text-sm text-slate-600">Location: {event.location}</p>}
        {outlook ? <>
          <a href={`/api/v1/calendar/microsoft/event-file/${encodeURIComponent(request.eventId)}`} className="mt-4 inline-block rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white hover:bg-indigo-700">Download calendar file (.ics)</a>
          <p className="mt-2 text-xs text-slate-500">Open the file with your calendar app or import it into Outlook. The event is already in your connected calendar; importing may create a duplicate.</p>
        </> : event.web_url && <a href={event.web_url} target="_blank" rel="noreferrer" className="mt-4 inline-block text-sm font-semibold text-indigo-700 hover:underline">Open in Google Calendar ↗</a>}
      </>}
    </section>
  </div>;
}

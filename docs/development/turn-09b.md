
## Turn 09B.1 correction

The follow-up fixed the Streamlit widget reset crash by using a rerun-safe reset transition,
invalidated stale submissions on method/upload/parse changes, enforced canonical hash
matching before provider setup, and added real nested duplicate-key parsing. Existing live
readiness coverage was updated to perform the explicit official submission required by the
professor workflow. Durable persistence/restoration remains deferred to Turn 09B.2.

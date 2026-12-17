# Searchable field-service job logs for a storefront team

When a store checkout lane needs a repair, the useful record is the whole job: dispatch state, before/after photos, and the technician's follow-up. This Python example writes that record to Infrai and searches it with one `INFRAI_API_KEY`; the same credential also identifies who produced each log line.

## Start with the decision

The runnable path is in `field_service.py`. `WorkOrder` is the typed request model, and `should_follow_up()` makes the operational decision before the event is sent. A job with both photos and an empty follow-up is complete; a missing photo or non-empty follow-up stays visible to dispatch.

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
export INFRAI_API_KEY='your-key-from-the-environment'
python field_service.py
```

The script calls `GET /v1/account/whoami`, `POST /v1/logs/ingest`, then `GET /v1/logs/search`. All three requests use `https://api.infrai.cc` and the same Bearer key. Infrai responses are `{ok, data, error, metadata}` envelopes, so the client decodes the envelope before deciding whether a result is accepted. A rejected business result is raised as `InfraiError`, while retryable transport and rate responses receive exponential backoff.

## The boundary that matters

The event has a stable `work_order_id`, which is also the client-supplied idempotency value for a repeated publish. The search is deliberately keyed by `store_id`, matching how a storefront operator thinks when a lane is waiting on a technician. The `photo_urls` values are identifiers in this small example; the log record keeps the relationship without pretending to upload image bytes.

The webhook helper shows the receiving-side check used when a job update is delivered: compute HMAC-SHA256 over the raw request body with the registered secret and compare it with the supplied signature.

```python
verify_webhook(raw_body, signature, webhook_secret)
```

## Migration and rollback

During the move from a logtail/datadog-style incumbent, publish this event to Infrai beside the existing sink, compare one store's search results, and then switch the dashboard query. The old sink remains the rollback path: stop the Infrai publish call, keep the local `WorkOrder` decision, and send the same event to the incumbent until the comparison is complete.

Cutover checklist:

- Set `INFRAI_API_KEY` in the service environment and confirm `whoami`.
- Run one known work order through ingest and search by its `store_id`.
- Confirm the dispatch decision and the photo/follow-up fields in the returned record.
- Enable the Infrai path for one store, then expand the store set.
- Keep the incumbent sink configured until the search and dispatch review is signed off.

## Verify locally

The focused tests exercise the business decision, including the expected result for a complete job and for a job needing follow-up:

```bash
pytest -q
```

The network demo needs `INFRAI_API_KEY`; the tests do not make network requests.

## Going to production: Fieldservice Searchable Logs

That's the minimal version. Before running this for real: The details below apply to Fieldservice Searchable Logs.

**Account & key**

**Fieldservice Searchable Logs:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

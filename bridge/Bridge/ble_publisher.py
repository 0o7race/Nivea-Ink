"""Publish Bridge snapshots over the reusable BLE transport."""
import logging
import news_source
import calendar_range

log = logging.getLogger(__name__)

def run(store, stop, now, usage_observation, transport_factory=None, interval=15):
    """Send fresh snapshots after connection and after subsequent collection rounds."""
    if transport_factory is None:
        from ble_transport import BleTransport
        transport_factory = BleTransport
    tx = transport_factory()
    try:
        while not stop.is_set():
            try:
                if not tx.is_connected:
                    tx.connect()
                with store.lock:
                    snapshot = store.snapshot()
                    news = news_source.current_view(store.news, now())
                    packets = [entry['snapshot'] for entry in snapshot['modules'].values()
                               if entry['snapshot'] is not None]
                    packets.append(news)
                    calendar = {k: snapshot[k] for k in ('mode', 'modules', 'calendarNext', 'errors')}
                    calendar['modules'] = {'calendar.today': snapshot['modules']['calendar.today']}
                    observation = usage_observation(store.diagnostic, now()) if store.mode == 'live' else None
                if store.mode == 'live':
                    try:
                        tx.send({'type': 'nivea.calendar.snapshot', 'payload': calendar})
                    except Exception as exc:
                        log.debug('Calendar snapshot unavailable: %s', exc)
                if observation is not None:
                    try:
                        tx.send({'type': 'nivea.usage.observation', 'payload': observation})
                    except Exception as exc:
                        log.debug('Usage observation unavailable: %s', exc)
                try:
                    request = tx.read_calendar_request()
                    fields = ("first", "day", "offset")
                    if isinstance(request, dict) and all(type(request.get(k)) is int for k in fields) and request["offset"] >= 0:
                        query = "first={first}&day={day}&offset={offset}".format(**request)
                        key = calendar_range.read_query(query)
                        with store.lock:
                            current = store.calendar_range
                        view = calendar_range.project(current, now(), *key)
                        tx.send({"type": "nivea.calendar.range", "payload": view})
                except Exception as exc:
                    log.warning('BLE calendar range unavailable: %s', exc)
                for packet in packets:
                    if stop.is_set():
                        break
                    try:
                        tx.send(packet)
                    except Exception as exc:
                        log.warning('BLE packet delivery failed: %s', exc)
                        if not tx.is_connected:
                            break
            except Exception as exc:
                log.warning('BLE synchronization failed: %s', exc)
            stop.wait(interval)
    finally:
        tx.close()

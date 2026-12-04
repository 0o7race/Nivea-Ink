"""Read-only Windows media and explicitly selected local protocol snapshots."""
import asyncio
import datetime as dt
import pathlib
from protocol.validate import load, validate

async def windows_session():
    from winrt.windows.media.control import GlobalSystemMediaTransportControlsSessionManager
    manager = await GlobalSystemMediaTransportControlsSessionManager.request_async()
    session = manager.get_current_session()
    if session is None:
        return None
    state = session.get_playback_info().playback_status.name.lower()
    if state not in ('playing', 'paused', 'stopped', 'closed'):
        raise ValueError('media session transitioning')
    if state in ('stopped', 'closed'):
        return None
    metadata = await session.try_get_media_properties_async()
    return state, metadata.title, metadata.artist, session.source_app_user_model_id

async def media_packet(read=windows_session):
    session = await asyncio.wait_for(read(), timeout=5)
    state, track, provider = 'stopped', None, 'Windows GSMTC'
    if session:
        state, title, artist, provider = session
        track = dict(title=title, artist=artist, durationMs=None, positionMs=None)
    return validate(dict(type='music.current', schemaVersion=1, source='computer',
                         provider=provider, updatedAt=dt.datetime.now(dt.timezone.utc).isoformat(timespec='milliseconds'),
                         data=dict(playbackState=state, track=track)))

def forwarded_online(root, key):
    # File access alone gives no evidence that a phone or Internet adapter is online.
    try:
        with (root/(key+'.status.json')).open('rb') as stream:
            raw=stream.read(513)
        if len(raw)>512:return False
        state=load(raw)
        if not isinstance(state,dict) or set(state)!={'online','checkedAt'} or state['online'] is not True:return False
        checked=dt.datetime.fromisoformat(state['checkedAt'].replace('Z','+00:00'))
        age=(dt.datetime.now(dt.timezone.utc)-checked).total_seconds()
        return 0<=age<45
    except (OSError,TypeError,ValueError,AttributeError):
        return False

def collect_once(store, args):
    if not args.no_media:
        try:
            store.put(asyncio.run(media_packet()))
            store.error('music.current')
        except Exception as exc:
            store.error('music.current', 'Media unavailable: '+type(exc).__name__)
    if args.import_dir:
        for key, kind, source in [('weather.current','weather.current','internet'),
                                  ('calendar.today','calendar.today',args.calendar_source),
                                  ('music.phone','music.current','phone')]:
            if not source or (key=='weather.current' and not (args.weather_place and args.weather_provider)):
                continue
            try:
                with (args.import_dir/(key+'.json')).open('rb') as stream:
                    p=validate(load(stream.read(65537)))
                if p['type']!=kind or p['source']!=source:
                    raise ValueError('source mismatch')
                if key=='weather.current' and (p['location']['name']!=args.weather_place or p['provider']!=args.weather_provider):
                    raise ValueError('weather binding mismatch')
                store.put(p)
                store.error(key,None if forwarded_online(args.import_dir,key) else "Forwarder connection unconfirmed")
            except (OSError, ValueError, OverflowError):
                store.error(key,'Forwarded source unavailable')


def collect_sources(store,args,stop):
    while not stop.is_set():
        collect_once(store,args)
        stop.wait(20)

"""In-process Kasa group controller and explicitly configured local camera URLs.

All python-kasa device objects live on one asyncio loop, never on FastAPI's
arbitrary request threads. Device control is limited to configured group names.
"""
import asyncio
from concurrent.futures import TimeoutError as FutureTimeout
import ipaddress
import json
import os
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit

import httpx

DEFAULT_CONFIG=Path(__file__).resolve().parent.parent/'data'/'home-devices.json'


def config_path():
    return Path(os.getenv('SIMON_LOCAL_HOME_CONFIG',str(DEFAULT_CONFIG)))


def local_url(value):
    if not isinstance(value,str):raise ValueError('Invalid camera URL')
    u=urlsplit(value)
    if u.scheme not in {'http','https'} or not u.hostname or u.username or u.password or u.fragment:
        raise ValueError('Camera URL must be local HTTP(S), without embedded credentials or fragments.')
    try:
        ip=ipaddress.ip_address(u.hostname)
        local=ip.is_private or ip.is_loopback or ip.is_link_local
        if ip.is_unspecified or ip.is_multicast:local=False
    except ValueError:
        local=u.hostname=='localhost' or u.hostname.endswith('.local')
    if not local:raise ValueError('Camera URL must point to a private IP, localhost, or .local host.')
    return value


def validate_config(value):
    if not isinstance(value,dict):raise ValueError('Local home configuration must be an object.')
    groups=value.get('lights',{});cameras=value.get('cameras',{})
    if not isinstance(groups,dict) or not isinstance(cameras,dict) or len(groups)+len(cameras)>100:
        raise ValueError('Invalid local home groups or cameras.')
    result={'lights':{},'cameras':{}}
    for kind,entries in [('lights',groups),('cameras',cameras)]:
        for alias,item in entries.items():
            name=alias.strip().lower()
            if not name or len(name)>80 or name in result['lights'] or name in result['cameras']:
                raise ValueError('Invalid or duplicate local device alias.')
            if kind=='lights':
                if not isinstance(item,list) or not 1<=len(item)<=20 or any(not isinstance(x,str) or not x.strip() or len(x)>128 for x in item):
                    raise ValueError('Each light group needs a list of 1–20 exact Kasa device names.')
                result[kind][name]=list(dict.fromkeys(x.strip().casefold() for x in item))
            else:
                if not isinstance(item,dict) or not (item.get('status_url') or item.get('snapshot_url')):
                    raise ValueError('Each camera needs a local status or snapshot URL.')
                result[kind][name]={k:local_url(item[k]) for k in ('status_url','snapshot_url') if item.get(k)}
    return result


def load_config():
    p=config_path()
    if not p.exists():return {'lights':{},'cameras':{}}
    try:
        if p.stat().st_size>100_000:raise ValueError('Local home configuration is too large.')
        return validate_config(json.loads(p.read_text(encoding='utf-8-sig')))
    except (OSError,ValueError) as exc:
        raise ValueError('Invalid local home configuration; review data/home-devices.json.') from exc


async def discover_devices():
    """Lazy import: SIMON can start without Kasa until native lights are used."""
    try:from kasa import Discover
    except ImportError as exc:raise RuntimeError('Install SIMON requirements to enable local Kasa control.') from exc
    user=os.getenv('SIMON_KASA_USERNAME');password=os.getenv('SIMON_KASA_PASSWORD')
    if bool(user)!=bool(password):raise RuntimeError('Set both Kasa credential environment variables, or neither.')
    kwargs={'discovery_timeout':4,'timeout':4}
    if user and password:kwargs.update(username=user,password=password)
    return await Discover.discover(**kwargs)


class KasaController:
    def __init__(self,discover=discover_devices):
        self.discover=discover
        self._guard=threading.Lock()
        self._loop=None;self._thread=None
        self._devices={};self._last_discovery=None
        self._lock=None

    def _ensure_loop(self):
        with self._guard:
            if self._loop is not None:return self._loop
            loop=asyncio.new_event_loop()
            ready=threading.Event()
            def work():
                asyncio.set_event_loop(loop)
                self._lock=asyncio.Lock()
                ready.set()
                try:loop.run_forever()
                finally:
                    pending=asyncio.all_tasks(loop)
                    for task in pending:task.cancel()
                    if pending:loop.run_until_complete(asyncio.gather(*pending,return_exceptions=True))
                    loop.close()
            thread=threading.Thread(target=work,name='simon-kasa',daemon=True)
            thread.start();ready.wait()
            self._loop=loop;self._thread=thread
            return loop

    @staticmethod
    async def _disconnect(device):
        try:await asyncio.wait_for(device.disconnect(),3)
        except Exception:pass

    async def _refresh(self):
        try:found=await asyncio.wait_for(self.discover(),12)
        except Exception as exc:raise RuntimeError('Kasa discovery failed. Check Wi-Fi, firewall and device credentials.') from exc
        old=self._devices;new={};duplicates=set()
        try:
            # Discover returns objects with aliases on older firmwares; update each
            # to populate aliases on newer devices. Never report credentials or IPs.
            async def identify(dev):
                try:
                    await asyncio.wait_for(dev.update(),4)
                    name=(dev.alias or '').strip().casefold()
                    return name,dev
                except Exception:return '',dev
            items=list(found.values())
            for offset in range(0,len(items),8):
                for name,dev in await asyncio.gather(*(identify(x) for x in items[offset:offset+8])):
                    if not name or name in duplicates:await self._disconnect(dev);continue
                    if name in new:
                        duplicates.add(name);await self._disconnect(new.pop(name));await self._disconnect(dev)
                    else:new[name]=dev
        except BaseException:
            await asyncio.gather(*(self._disconnect(dev) for dev in found.values()),return_exceptions=True)
            raise
        self._devices=new;self._last_discovery=time.monotonic()
        for dev in old.values():
            if all(dev is not other for other in new.values()):await self._disconnect(dev)

    async def _group(self,names,on=None):
        async with self._lock:
            now=time.monotonic()
            if self._last_discovery is None or (any(n not in self._devices for n in names) and now-self._last_discovery>=30):
                await self._refresh()
            if any(n not in self._devices for n in names):
                raise RuntimeError('A configured Kasa group member is missing or ambiguous. Check device names and LAN discovery.')
            devices=[self._devices[n] for n in names]
            async def update(dev):
                await asyncio.wait_for(dev.update(),5)
                value=dev.is_on
                if type(value) is not bool:raise RuntimeError('Device did not report switch state')
                return value
            try:
                # Preflight all members before attempting any writes.
                states=await asyncio.gather(*(update(dev) for dev in devices),return_exceptions=True)
                if any(isinstance(v,BaseException) for v in states):raise RuntimeError('One or more Kasa devices could not be read.')
            except Exception:
                self._last_discovery=None
                raise
            if on is None:return {'state':'on' if all(states) else 'mixed' if any(states) else 'off','on_count':sum(states),'total':len(states)}
            # Only known members, one serialized group operation at a time.
            async def change(dev):
                await asyncio.wait_for(dev.turn_on() if on else dev.turn_off(),5)
                return await update(dev)
            results=await asyncio.gather(*(change(dev) for dev in devices),return_exceptions=True)
            if any(type(v) is not bool or v!=on for v in results):
                self._last_discovery=None
                raise RuntimeError('Kasa group command could not be fully verified; some members may have changed. Refresh status.')
            return {'state':'on' if on else 'off','on_count':sum(results),'total':len(results)}

    def group(self,names,on=None):
        loop=self._ensure_loop()
        future=asyncio.run_coroutine_threadsafe(self._group(names,on),loop)
        try:return future.result(timeout=35)
        except FutureTimeout as exc:
            future.cancel()
            raise RuntimeError('Kasa operation timed out; refresh state before retrying.') from exc
        except RuntimeError:raise
        except Exception as exc:raise RuntimeError('Kasa device request failed. Check LAN connectivity.') from exc

    def close(self):
        with self._guard:
            if self._loop is None:return
            loop,thread=self._loop,self._thread
            async def cleanup():
                async with self._lock:
                    await asyncio.gather(*(self._disconnect(d) for d in self._devices.values()))
                    self._devices={};self._last_discovery=None
            f=asyncio.run_coroutine_threadsafe(cleanup(),loop)
            try:f.result(timeout=5)
            except Exception:f.cancel()
            loop.call_soon_threadsafe(loop.stop);thread.join(timeout=6)
            self._loop=None;self._thread=None


class LocalHome:
    def __init__(self,controller=None):
        self.kasa=controller or KasaController()

    def aliases(self):
        cfg=load_config()
        return {**{a:'native_kasa.'+a for a in cfg['lights']},**{a:'native_camera.'+a for a in cfg['cameras']}}

    def camera(self,alias):
        cfg=load_config()['cameras'].get(alias)
        if not cfg:raise ValueError('Unknown local camera')
        return cfg

    def details(self,entity):
        kind,alias=entity.split('.',1)
        if kind=='native_kasa':
            names=load_config()['lights'].get(alias)
            if not names:raise ValueError('Unknown Kasa group.')
            return self.kasa.group(names)
        url=self.camera(alias)
        try:
            with httpx.Client(timeout=5,trust_env=False,follow_redirects=False) as client:
                with client.stream('GET',url.get('status_url') or url['snapshot_url']) as response:
                    response.raise_for_status()
            return {'state':'online'}
        except httpx.HTTPError:return {'state':'offline'}

    def switch(self,entity,on):
        alias=entity.split('.',1)[1];names=load_config()['lights'].get(alias)
        if not names:raise ValueError('Unknown Kasa group.')
        return self.kasa.group(names,on)

    def snapshot(self,entity):
        url=self.camera(entity.split('.',1)[1]).get('snapshot_url')
        if not url:raise ValueError('Configure a supported snapshot URL for this camera.')
        try:
            with httpx.Client(timeout=8,trust_env=False,follow_redirects=False) as client:
                with client.stream('GET',url) as response:
                    response.raise_for_status()
                    mime=response.headers.get('content-type','').split(';')[0]
                    if mime not in {'image/jpeg','image/png','image/webp'}:raise ValueError('Camera did not return a supported still image.')
                    body=bytearray()
                    for chunk in response.iter_bytes():
                        body.extend(chunk)
                        if len(body)>5_000_000:raise ValueError('Camera snapshot too large.')
                    return bytes(body),mime
        except httpx.HTTPError as exc:raise RuntimeError('Local camera snapshot unavailable.') from exc

    def close(self):self.kasa.close()

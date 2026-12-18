"""Narrow Home Assistant REST bridge. Only configured aliases are addressable."""
import json
import math
import os
import re
import httpx
from urllib.parse import urlsplit
from .local_home import LocalHome, config_path

DOMAINS={'light','switch','climate','camera','binary_sensor','sensor','event'}

class Home:
    def __init__(self, enabled=True):
        self.enabled=enabled
        self.local=LocalHome()

    def configured(self):
        return bool(self.ha_configured() or os.getenv("SIMON_DASHBOARD_URL") or config_path().exists())

    def ha_configured(self):
        return bool(os.getenv("SIMON_HOME_URL") and os.getenv("SIMON_HOME_TOKEN"))

    def config(self):
        if not self.enabled:raise ValueError('Smart home requires password-protected LAN mode or localhost.')
        base=os.getenv('SIMON_HOME_URL','').rstrip('/')
        token=os.getenv('SIMON_HOME_TOKEN','')
        if not base or not token:raise ValueError('Configure Home Assistant URL and token first.')
        u=urlsplit(base)
        if u.scheme not in {'http','https'} or not u.hostname or u.username or u.password or u.query or u.fragment or u.path:raise ValueError('Invalid Home Assistant URL')
        devices=json.loads(os.getenv('SIMON_HOME_DEVICES','{}'))
        if not isinstance(devices,dict):raise ValueError('Invalid device aliases')
        aliases={}
        for name,entity in devices.items():
            if not isinstance(entity,str) or not re.fullmatch(r'[a-z_]+\.[a-z0-9_]+',entity) or entity.split('.')[0] not in DOMAINS:raise ValueError('Invalid device entity')
            normalized=name.strip().lower()
            if not normalized or len(normalized)>80:raise ValueError('Invalid alias')
            aliases[normalized]=entity
        return base,token,aliases

    def dashboard_config(self):
        """Reuse the existing dashboard's Kasa group and camera status API."""
        if not self.enabled:raise ValueError('Smart home requires password-protected LAN mode or localhost.')
        base=os.getenv('SIMON_DASHBOARD_URL','').rstrip('/')
        u=urlsplit(base)
        if u.scheme not in {'http','https'} or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError('Invalid dashboard backend URL')
        groups=json.loads(os.getenv('SIMON_DASHBOARD_DEVICES','{}'))
        if not isinstance(groups,dict):raise ValueError('Invalid dashboard devices')
        aliases={}
        for alias,entity in groups.items():
            if not isinstance(entity,str) or not re.fullmatch(r'(?:kasa|dashboard_camera)\.[a-zA-Z0-9_-]{1,64}',entity):
                raise ValueError('Invalid dashboard group or camera ID')
            name=alias.strip().lower()
            if not name or len(name)>80:raise ValueError('Invalid alias')
            aliases[name]=entity
        return base,aliases

    def aliases(self):
        if not self.enabled:raise ValueError('Smart home requires password-protected LAN mode or localhost.')
        aliases=self.config()[2] if self.ha_configured() else {}
        if os.getenv('SIMON_DASHBOARD_URL'):
            for name,entity in self.dashboard_config()[1].items():
                if name in aliases:raise ValueError('Duplicate smart home alias across backends')
                aliases[name]=entity
        for name,entity in self.local.aliases().items():
            if name in aliases:raise ValueError('Duplicate smart home alias across backends')
            aliases[name]=entity
        if not self.configured():raise ValueError('Import your kitchen dashboard or configure Home Assistant first.')
        return aliases

    def dashboard_request(self,path,write=False):
        base,_=self.dashboard_config()
        try:
            with httpx.Client(timeout=8,trust_env=False,follow_redirects=False) as client:
                r=client.post(base+path) if write else client.get(base+path)
                r.raise_for_status()
                value=r.json()
                if not isinstance(value,dict):raise ValueError('Invalid dashboard response')
                return value
        except (httpx.HTTPError,ValueError) as exc:
            raise RuntimeError('Existing dashboard backend unavailable or returned invalid data.') from exc

    @staticmethod
    def domain(entity):
        kind=entity.split('.')[0]
        return {'kasa':'light','dashboard_camera':'camera','native_kasa':'light','native_camera':'camera'}.get(kind,kind)

    def devices(self):
        result=[]
        for name,entity in self.aliases().items():
            provider=('Built-in Kasa' if entity.startswith('native_kasa.') else 'Local camera' if entity.startswith('native_camera.') else
                      'Kitchen dashboard' if entity.startswith(('kasa.','dashboard_camera.')) else 'Home Assistant')
            snapshot=entity.startswith('camera.') or (entity.startswith('native_camera.') and bool(self.local.camera(name).get('snapshot_url')))
            result.append({'alias':name,'domain':self.domain(entity),'provider':provider,'snapshot':snapshot})
        return result

    def close(self):self.local.close()

    def details(self,alias):
        entity=self.entity(alias)
        kind,id=entity.split('.',1)
        info={'alias':alias,'domain':self.domain(entity),'state':'unknown'}
        if kind in {'native_kasa','native_camera'}:return {**info,**self.local.details(entity)}
        if kind=='kasa':
            result=self.dashboard_request('/kasa/'+id)
            if type(result.get('is_on')) is not bool:raise RuntimeError('Dashboard did not return a light state.')
            return {**info,'state':'on' if result['is_on'] else 'off'}
        if kind=='dashboard_camera':
            result=self.dashboard_request('/cameras/'+id+'/status')
            if type(result.get('online')) is not bool:raise RuntimeError('Dashboard did not return a camera state.')
            return {**info,'state':'online' if result['online'] else 'offline'}
        result=self.request('/api/states/'+entity)
        info['state']=str(result.get('state','unknown'))
        if kind=='climate':
            attrs=result.get('attributes',{})
            native=self.request('/api/config').get('unit_system',{}).get('temperature')
            def number(key):
                v=attrs.get(key)
                return v if type(v) in (float,int) and math.isfinite(v) else None
            info.update(current=number('current_temperature'),target=number('temperature'),
                        unit=native if native in {'°F','°C'} else None,
                        controllable=info['state'] in {'heat','cool','auto'} and native in {'°F','°C'} and number('temperature') is not None)
        return info

    def request(self,path,body=None,image=False):
        base,token,_=self.config()
        try:
            with httpx.Client(timeout=10,trust_env=False,follow_redirects=False,headers={'Authorization':'Bearer '+token}) as client:
                if image:
                    with client.stream('GET',base+path) as r:
                        r.raise_for_status()
                        mime=r.headers.get('content-type','').split(';')[0]
                        if mime not in {'image/jpeg','image/png','image/webp'}:raise ValueError('Camera did not provide a supported image')
                        data=bytearray()
                        for chunk in r.iter_bytes():
                            data.extend(chunk)
                            if len(data)>5_000_000:raise ValueError('Camera image too large')
                        return bytes(data),mime
                r=client.get(base+path) if body is None else client.post(base+path,json=body)
                r.raise_for_status()
                return r.json()
        except httpx.HTTPError as exc:
            raise RuntimeError('Home Assistant request failed; check connection, permissions and device availability.') from exc

    def entity(self,alias):
        alias=alias.strip().lower()
        entity=self.aliases().get(alias)
        if not entity:raise ValueError('Unknown device. Ask "list smart home devices".')
        return entity

    def state(self,alias):
        entity=self.entity(alias)
        if entity.startswith(('kasa.','dashboard_camera.','native_kasa.','native_camera.')):
            detail=self.details(alias)
            count=f" ({detail['on_count']}/{detail['total']} on)" if 'on_count' in detail else ''
            return f"{alias}: {detail['state']}{count}."
        s=self.request('/api/states/'+entity)
        state=str(s.get('state','unknown'))
        if entity.startswith('climate.'):
            a=s.get('attributes',{})
            return f"{alias}: {state}; current temperature {a.get('current_temperature','unknown')}; target {a.get('temperature','unknown')} (Home Assistant configured units)."
        return f"{alias}: {state}."

    def switch(self,alias,on):
        entity=self.entity(alias);domain=entity.split('.')[0]
        if domain=='native_kasa':
            result=self.local.switch(entity,on)
            return f"{alias}: {result['state']} ({result['on_count']}/{result['total']} on)."
        if domain=='kasa':
            self.dashboard_request('/kasa/'+entity.split('.',1)[1]+'/'+('on' if on else 'off'),write=True)
            return 'Command sent. '+self.state(alias)
        if domain not in {'switch','light'}:raise ValueError('Only configured lights and switches can be turned on or off.')
        self.request('/api/services/'+domain+'/turn_'+('on' if on else 'off'),{'entity_id':entity})
        return 'Command sent. '+self.state(alias)

    def temperature(self,alias,value,unit=None):
        entity=self.entity(alias)
        if not entity.startswith('climate.'):raise ValueError('That is not a thermostat.')
        cfg=self.request('/api/config')
        native=cfg.get('unit_system',{}).get('temperature')
        if native not in {'°F','°C'}:raise ValueError('Unknown thermostat temperature unit.')
        if unit and unit!=native[-1].lower():
            value=(value-32)*5/9 if unit=='f' else value*9/5+32
        # Conservative range plus device limits; no changing HVAC mode or safety settings.
        low,high=(50,90) if native=='°F' else (10,32)
        s=self.request('/api/states/'+entity)
        a=s.get('attributes',{})
        low=max(low,float(a.get('min_temp',low)));high=min(high,float(a.get('max_temp',high)))
        if not low<=value<=high:raise ValueError(f'Temperature must be between {low:g} and {high:g} {native}.')
        if s.get('state') not in {'heat','cool','auto','heat_cool'}:raise ValueError('Thermostat must already be in an active supported mode.')
        if s.get('state')=='heat_cool':raise ValueError('Heat/cool range mode requires separate low/high targets; not supported yet.')
        self.request('/api/services/climate/set_temperature',{'entity_id':entity,'temperature':round(value,1)})
        return 'Temperature command sent. '+self.state(alias)

    def snapshot(self,alias):
        entity=self.entity(alias)
        if entity.startswith('native_camera.'):return self.local.snapshot(entity)
        if not entity.startswith('camera.'):raise ValueError('Not a configured camera.')
        return self.request('/api/camera_proxy/'+entity,image=True)

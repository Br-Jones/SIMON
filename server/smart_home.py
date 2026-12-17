"""Narrow Home Assistant REST bridge. Only configured aliases are addressable."""
import json
import os
import re
import httpx
from urllib.parse import urlsplit

DOMAINS={'light','switch','climate','camera','binary_sensor','sensor','event'}

class Home:
    def __init__(self, enabled=True):
        self.enabled=enabled

    def configured(self):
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

    def aliases(self):
        return self.config()[2]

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
        s=self.request('/api/states/'+entity)
        state=str(s.get('state','unknown'))
        if entity.startswith('climate.'):
            a=s.get('attributes',{})
            return f"{alias}: {state}; current temperature {a.get('current_temperature','unknown')}; target {a.get('temperature','unknown')} (Home Assistant configured units)."
        return f"{alias}: {state}."

    def switch(self,alias,on):
        entity=self.entity(alias);domain=entity.split('.')[0]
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
        if not entity.startswith('camera.'):raise ValueError('Not a configured camera.')
        return self.request('/api/camera_proxy/'+entity,image=True)

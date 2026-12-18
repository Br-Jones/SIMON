"""Small-model-friendly deterministic action routing. Explicit commands only."""
import math
import re
import time
from .skills import normalize
from .device_resolution import resolve, switch_intent, exact_or_subset, tokens, DEVICE_WORDS

def duration_words(seconds):
    seconds=max(0,math.ceil(seconds))
    parts=[]
    for name,size in [('hour',3600),('minute',60),('second',1)]:
        n,seconds=divmod(seconds,size)
        if n:parts.append(f"{n} {name}{'s' if n!=1 else ''}")
    return ' and '.join(parts) or '0 seconds'

def timer_command(text, rows, dismiss, now=time.time):
    t=normalize(text).strip().rstrip('?.!')
    if not re.search(r'\btimers?\b',t):return None
    cancel=bool(re.fullmatch(r'(?:please )?(?:cancel|dismiss|stop|clear|delete) (?:my |the |all |next |finished |expired )?timers?(?: (?:all|next|finished|expired|[a-f0-9]{16}))?',t))
    status=bool(re.fullmatch(r'(?:how (?:much time|much|long)(?: is| do i have)? (?:left|remaining)(?: on| for| in)? (?:my |the )?timer(?:s)?|how much time (?:is )?left on (?:my |the )?timer|how long (?:is )?(?:on|until) (?:my |the )?timer|(?:what(?: is|\x27s) (?:left on|the status of) (?:my |the )?timer)|(?:list|show|check) (?:my |the |active )?timers?|timer status)',t))
    if not (cancel or status):return None
    items=rows()
    if not items:return 'There are no active or finished timers.'
    if cancel:
        if 'all' in t.split():chosen=items
        elif 'finished' in t.split() or 'expired' in t.split():chosen=[x for x in items if x['expired']]
        elif 'next' in t.split():chosen=items[:1]
        elif len(items)==1:chosen=items
        else:
            ids=re.findall(r'\b[a-f0-9]{16}\b',t)
            chosen=[x for x in items if x['id'] in ids]
            if not chosen:return 'There are multiple timers. Say "cancel next timer", "dismiss finished timers", or "cancel all timers".'
        if not chosen:return 'No matching timers.'
        for x in chosen:dismiss(x['id'])
        return f"Dismissed {len(chosen)} timer{'s' if len(chosen)!=1 else ''}."
    return '\n'.join(f"Timer {i+1}: "+('finished' if x['expired'] else duration_words(x['due']-now())+' remaining')+'.' for i,x in enumerate(items))

def agent_command(text,tasks,home,minecraft,online,choose_device=None):
    raw=text.strip().rstrip('?.!')
    t=normalize(raw).strip()
    try:
        if re.fullmatch(r'(?:what are you working on|(?:list|show|check) (?:my |active )?tasks|task status)',t):
            rows=tasks.list()[:12]
            return '\n'.join(f"Task {x['id']}: {x['topic']} — {x['status']} ({x['runs']} runs, {x['failures']} failures)." for x in rows) or 'No tasks yet.'
        m=re.fullmatch(r'(?:cancel|stop) task (\d+)',t)
        if m:return 'Task cancelled.' if tasks.cancel(int(m[1])) else 'No active task with that number.'
        m=re.fullmatch(r'(?:report (?:on|for) task|task report|status of task|how is task) (\d+)(?: going)?',t)
        if m:
            x=tasks.report(int(m[1]))
            return f"Task {x['id']}: {x['status']}. {x['runs']} checks, {x['failures']} failures. Last result: {x['result'] or 'none'}. {x['error']}" if x else 'Task not found.'
        if re.fullmatch(r'(?:is (?:my |the )?minecraft server (?:up|online|running)|(?:check|status of) (?:my |the )?minecraft server|minecraft (?:server )?status|how many (?:players|people) (?:are )?(?:on|playing on) (?:my |the )?minecraft server)',t):return minecraft.describe()
        m=re.fullmatch(r'(?:start monitoring|monitor|watch) (?:my |the )?minecraft server(?: for (?:the next )?(\d+|a|an) (hours?|days?|weeks?))?',t)
        if m:
            minecraft.config()
            d=(1 if m[1] in {'a','an'} else int(m[1]))*{'h':3600,'d':86400,'w':604800}[m[2][0]] if m[1] else None
            id=tasks.create('minecraft','Minecraft server monitoring',60,d)
            return f"Task {id} scheduled. I will check Minecraft every minute and notify you when its status changes"+(' and at the end.' if d else '.')
        if re.fullmatch(r'(?:stop|cancel) (?:monitoring|watching) (?:my |the )?minecraft server',t):
            active=[x for x in tasks.list() if x['kind']=='minecraft' and x['status'] in {'queued','paused','running'}]
            return 'Minecraft monitoring stopped.' if active and tasks.cancel(active[0]['id']) else 'Minecraft monitoring is not active.'
        m=re.fullmatch(r'(?:research|learn about|build (?:your|the) knowledge base (?:on|about)) (.+?)(?: (every day|daily|every week|weekly))?(?: and (?:save (?:it|the results)|add (?:it|the results) to (?:your|the) knowledge base))?',raw,re.I)
        if m and not raw.lower().startswith('research project '):
            if not online():return 'Enable public internet lookups before starting research.'
            topic=m[1].strip()
            if len(topic)>240 or len(topic)<2:return 'Specify a public research topic between 2 and 240 characters.'
            interval=86400 if (m[2] or '').lower() in {'every day','daily'} else 604800 if m[2] else 0
            id=tasks.create('research',topic,interval)
            return f"Research task {id} queued. I will save public sources to my local knowledge library"+(' on a recurring schedule.' if interval else ' and notify you when finished.')
        if re.fullmatch(r'(?:list|show) (?:my |the )?smart home devices',t):
            return 'Configured devices: '+(', '.join(home.aliases()) or 'none')+'.'
        intent=switch_intent(text)
        if intent:
            name,action,explicit=intent
            if explicit or tokens(name)&DEVICE_WORDS or home.enabled and home.configured():
                try:
                    aliases=home.aliases()
                except ValueError:
                    if explicit or tokens(name)&DEVICE_WORDS:raise
                    aliases={}
                switches={a for a,e in aliases.items() if home.domain(e) in {'light','switch'}}
                if name.strip().casefold() in aliases and name.strip().casefold() not in switches:
                    return 'Only configured lights and switches can be turned on or off.'
                # A non-device bare phrase (e.g. "the game is on") is not a smart-home request.
                if explicit or tokens(name)&DEVICE_WORDS or exact_or_subset(name,switches):
                    alias,message=resolve(name,sorted(switches),choose_device,action)
                    return message if message else home.switch(alias,action=='on')
        m=re.fullmatch(r'(?:set|adjust) (?:the )?(.+?) to (\d+(?:\.\d+)?)\s*(?:degrees?\s*)?(fahrenheit|celsius|f|c)?',t)
        if m and not re.search(r'\btimer\b',m[1]):
            if 'thermostat' in m[1] or (home.enabled and home.configured() and m[1].strip().lower() in home.aliases()):
                return home.temperature(m[1],float(m[2]),m[3][0] if m[3] else None)
        m=re.fullmatch(r'(?:check|status of|what is the status of|what is the temperature of|what temperature is|what.s the temperature of) (?:the )?(.+)',raw,re.I)
        if not m:m=re.fullmatch(r'(?:is|are) (?:the )?(.+?) (?:on|off)',raw,re.I)
        if m:
            # Read-only name resolution uses the same canonical allowlist.
            name=m[1].lower()
            if home.enabled and home.configured():
                aliases=home.aliases()
                if exact_or_subset(name,aliases) or tokens(name)&DEVICE_WORDS:
                    alias,message=resolve(name,sorted(aliases),choose_device)
                    return message if message else home.state(alias)
            elif tokens(name)&DEVICE_WORDS:
                return home.state(name)
        m=re.fullmatch(r'(?:show|view) (?:the )?(.+?)(?: snapshot)?',raw,re.I)
        if m and re.search(r'camera|doorbell',m[1],re.I):
            entity=home.entity(m[1])
            if home.domain(entity)!='camera':return 'That is not a configured camera.'
            return 'Open the Smart Home panel and choose Snapshot for '+m[1]+'.'
    except (ValueError,RuntimeError) as exc:
        return str(exc)
    return None

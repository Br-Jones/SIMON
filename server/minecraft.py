"""Read-only Java Edition server-list status (no RCON, login or game commands)."""
import io
import json
import os
import socket
import struct
import time

def config():
    host=os.getenv('SIMON_MINECRAFT_HOST','').strip()
    if not host: raise ValueError('Configure SIMON_MINECRAFT_HOST first.')
    port=int(os.getenv('SIMON_MINECRAFT_PORT','25565'))
    if not 1<=port<=65535 or len(host.encode())>255: raise ValueError('Invalid Minecraft address')
    return host,port

def varint(n):
    n &= 0xffffffff
    out=bytearray()
    while n>=128:
        out.append((n&127)|128);n>>=7
    out.append(n)
    return bytes(out)

def read_varint(read):
    n=0
    for i in range(5):
        b=read(1)
        if len(b)!=1: raise ValueError('Truncated Minecraft packet')
        n|=(b[0]&127)<<(7*i)
        if b[0]<128:return n
    raise ValueError('Invalid Minecraft packet')

def packet(payload): return varint(len(payload))+payload

def status():
    host,port=config()
    start=time.monotonic()
    deadline=start+5
    try:
        with socket.create_connection((host,port),timeout=4) as sock:
            def read(n):
                out=bytearray()
                while len(out)<n:
                    left=deadline-time.monotonic()
                    if left<=0:raise TimeoutError()
                    sock.settimeout(left)
                    chunk=sock.recv(n-len(out))
                    if not chunk:raise ValueError('Incomplete status')
                    out.extend(chunk)
                return bytes(out)
            name=host.encode()
            sock.sendall(packet(b'\x00'+varint(-1)+varint(len(name))+name+struct.pack('>H',port)+b'\x01')+packet(b'\x00'))
            size=read_varint(read)
            if not 1<=size<=131072:raise ValueError('Invalid Minecraft packet size')
            buf=io.BytesIO(read(size))
            if read_varint(buf.read)!=0:raise ValueError('Invalid Minecraft status')
            length=read_varint(buf.read)
            if length!=len(buf.getbuffer())-buf.tell():raise ValueError('Invalid Minecraft status length')
            data=json.loads(buf.read(length))
            players=data.get('players',{})
            online,maximum=players.get('online'),players.get('max')
            if type(online)!=int or type(maximum)!=int or min(online,maximum)<0:raise ValueError('Missing player counts')
            return {'online':True,'players':online,'max_players':maximum,'response_ms':round((time.monotonic()-start)*1000),'version':str(data.get('version',{}).get('name','unknown'))[:100]}
    except (OSError,ValueError,TypeError,AttributeError) as exc:
        raise RuntimeError('Minecraft Java status unavailable (server may be offline or status disabled).') from exc

def describe():
    s=status()
    return f"Minecraft is responding: {s['players']}/{s['max_players']} players; status response {s['response_ms']} ms; version {s['version']}."

"""Opt-in LAN access with shared HTTP Basic authentication and same-origin checks."""
import base64,binascii,hmac,ipaddress
from urllib.parse import urlsplit

def private_ipv4(value):
    try:
        addr=ipaddress.IPv4Address(value)
        return any(addr in ipaddress.IPv4Network(net) for net in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
    except (ValueError,TypeError):return False

def valid_auth(header,password):
    if not password or len(password)<16:return False
    try:
        scheme,encoded=header.split(" ",1)
        if scheme.lower()!="basic":return False
        supplied=base64.b64decode(encoded,validate=True)
        return hmac.compare_digest(supplied,("simon:"+password).encode("utf-8"))
    except (ValueError,TypeError,binascii.Error):return False

def access(client,host,origin,scheme,authority,authorization,lan,password,bind_ip,no_password=False):
    local_client=client in {"127.0.0.1","::1","testclient"}
    local_host=host in {"localhost","127.0.0.1","::1","testserver"}
    if not lan:
        if not local_client or not local_host:return 403
    else:
        if not (local_client or private_ipv4(client)):return 403
        if not (local_host or (host==bind_ip and private_ipv4(bind_ip))):return 403
    if origin:
        try:
            u=urlsplit(origin)
            if u.scheme!=scheme or u.netloc.lower()!=authority.lower() or u.path or u.query or u.fragment or u.username:return 403
        except ValueError:return 403
    if lan and not no_password and not valid_auth(authorization,password):return 401
    return 200

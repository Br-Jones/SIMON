"""Bounded public HTML reader. Connect to a validated public IP, not a second DNS lookup."""
import socket, ssl, ipaddress, http.client, re
from urllib.parse import urlsplit,urljoin
from html.parser import HTMLParser
from .http_config import PUBLIC_HEADERS

MAX_BYTES=1000000
def public_addresses(host,port):
    addresses=list(dict.fromkeys(x[4][0] for x in socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)))
    if not addresses or any(not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast for a in addresses):
        raise ValueError("Non-public address blocked")
    return addresses
def target(url):
    u=urlsplit(url)
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password or u.port not in (None,80 if u.scheme=="http" else 443):
        raise ValueError("Invalid public URL")
    return u
class Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.skip=0;self.parts=[];self.main=[];self.focus=0;self.cell_count=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","nav","footer","header","aside","noscript","svg","form"):self.skip+=1
        if tag in ("article","main") and not self.skip:self.focus+=1
        if tag=="tr":self.cell_count=0
        if tag in ("td","th") and not self.skip:
            if self.cell_count:
                self.parts.append(" | ")
                if self.focus:self.main.append(" | ")
            self.cell_count+=1
        if tag in ("p","article","main","section","div","h1","h2","h3","li","br","tr") and not self.skip:
            self.parts.append("\n")
            if self.focus:self.main.append("\n")
    def handle_endtag(self,tag):
        if tag in ("script","style","nav","footer","header","aside","noscript","svg","form") and self.skip:self.skip-=1
        if tag in ("p","li","h1","h2","h3","tr","div") and not self.skip:
            self.parts.append("\n")
            if self.focus:self.main.append("\n")
        if tag in ("article","main") and self.focus and not self.skip:self.focus-=1
    def handle_data(self,data):
        if not self.skip:
            self.parts.append(data)
            if self.focus:self.main.append(data)
    def text(self):
        focused="".join(self.main).strip()
        return focused if len(focused)>300 else "".join(self.parts)
def read_page(url,allowed):
    # No cookies, proxy credentials, scripts or arbitrary ports. Revalidate redirects.
    for _ in range(3):
        if not allowed():raise ValueError("Lookup disabled")
        u=target(url);host=u.hostname;port=u.port or (443 if u.scheme=="https" else 80)
        ip=public_addresses(host,port)[0]
        if not allowed():raise ValueError("Lookup disabled")
        conn=http.client.HTTPSConnection(host,port,timeout=5,context=ssl.create_default_context()) if u.scheme=="https" else http.client.HTTPConnection(host,port,timeout=5)
        conn._create_connection=lambda address,timeout=None,source_address=None:socket.create_connection((ip,port),timeout,source_address)
        try:
            path=(u.path or "/")+("?" +u.query if u.query else "")
            conn.request("GET",path,headers={**PUBLIC_HEADERS,"Accept":"text/html,text/plain","Accept-Encoding":"identity"})
            response=conn.getresponse()
            if response.status in (301,302,303,307,308):
                location=response.getheader("Location")
                if not location:raise ValueError("Missing redirect")
                url=urljoin(url,location);continue
            if response.status!=200:raise ValueError("HTTP "+str(response.status))
            content=response.getheader("Content-Type","").lower()
            if not ("text/html" in content or "text/plain" in content):raise ValueError("Not readable text")
            if response.getheader("Content-Encoding","identity").lower()!="identity":raise ValueError("Unsupported encoding")
            # Bounded size and socket time; don't fetch images, scripts, or linked assets.
            raw=response.read(MAX_BYTES+1)
            if len(raw)>MAX_BYTES:raise ValueError("Page too large")
            charset=re.search(r"charset=([\w-]+)",content)
            try:body=raw.decode(charset[1] if charset else "utf-8",errors="replace")
            except LookupError:body=raw.decode("utf-8",errors="replace")
            if "text/html" in content:
                parser=Reader();parser.feed(body);body=parser.text()
            return re.sub(r"[ \t\r]+"," ",re.sub(r"\n\s*\n","\n",body)).strip()[:50000]
        finally:conn.close()
    raise ValueError("Too many redirects")

import os,re,socket,subprocess,time
def parse_ping(text):
    m=re.search(r"(\d+) packets transmitted, (\d+) received, ([\d.]+)% packet loss",text)
    r=re.search(r"rtt min/avg/max/mdev = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)",text)
    if not m: return None
    return {"sent":int(m.group(1)),"received":int(m.group(2)),"loss_percent":float(m.group(3)),
            "avg_ms":float(r.group(2)) if r else None,"jitter_ms":float(r.group(4)) if r else None}
def ping(host,count=5):
    try:
        out=subprocess.run(["ping","-c",str(count),"-W","2",host],capture_output=True,text=True,timeout=count*3+5)
        return parse_ping(out.stdout+out.stderr)
    except Exception: return None
def gateway():
    try:
        for line in open("/proc/net/route"):
            p=line.split()
            if len(p)>2 and p[1]=="00000000":
                raw=int(p[2],16); return ".".join(str((raw>>(8*i))&255) for i in range(4))
    except Exception: pass
    return None
def dns_time(host="open-meteo.com"):
    t=time.time()
    try: socket.getaddrinfo(host,443); return round((time.time()-t)*1000,1)
    except Exception: return None
def parse_arp(text):
    devices=[]
    for line in text.strip().splitlines()[1:]:
        p=line.split()
        if len(p)>=6 and p[3]!="00:00:00:00:00:00":
            devices.append({"ip":p[0],"mac":p[3],"interface":p[5]})
    return devices
def devices():
    found={}
    try:
        for d in parse_arp(open("/proc/net/arp").read()): found[d["ip"]]=d
    except Exception: pass
    try:
        out=subprocess.run(["ip","neigh","show"],capture_output=True,text=True,timeout=5).stdout
        for line in out.splitlines():
            m=re.match(r"(\d+\.\d+\.\d+\.\d+) dev (\S+).*lladdr ([0-9a-f:]{17})",line)
            if m: found[m.group(1)]={"ip":m.group(1),"mac":m.group(3),"interface":m.group(2)}
    except Exception: pass
    result=[]
    for d in sorted(found.values(),key=lambda x:[int(i) for i in x["ip"].split(".")]):
        name=""
        try: name=socket.gethostbyaddr(d["ip"])[0]
        except Exception: pass
        result.append({**d,"name":name})
    return result
def parse_wireless(text):
    for line in text.splitlines()[2:]:
        p=line.split()
        if len(p)>=4:
            try: return {"interface":p[0].rstrip(":"),"signal_dbm":float(p[3].rstrip("."))}
            except ValueError: pass
    return None
def wifi():
    try: return parse_wireless(open("/proc/net/wireless").read())
    except Exception: return None
def interface_traffic():
    out=[]
    try:
        for line in open("/proc/net/dev").read().splitlines()[2:]:
            name,rest=line.split(":",1); p=rest.split()
            if name.strip()!="lo": out.append({"interface":name.strip(),"rx_mb":round(int(p[0])/1048576,1),"tx_mb":round(int(p[8])/1048576,1)})
    except Exception: pass
    return out
def health():
    h={}
    try: h["load_1m"]=round(os.getloadavg()[0],2)
    except Exception: pass
    try: h["uptime_hours"]=round(float(open("/proc/uptime").read().split()[0])/3600,1)
    except Exception: pass
    try: h["temp_c"]=round(int(open("/sys/class/thermal/thermal_zone0/temp").read())/1000,1)
    except Exception: pass
    try:
        s=os.statvfs("/"); h["disk_free_gb"]=round(s.f_bavail*s.f_frsize/1073741824,1)
    except Exception: pass
    return h
def default_interface():
    try:
        for line in open("/proc/net/route"):
            p=line.split()
            if len(p)>2 and p[1]=="00000000": return p[0]
    except Exception: pass
    return None
def connection_name():
    """Nome della rete a cui e' collegato il Raspberry: SSID se Wi-Fi,
    'cavo Ethernet' se via cavo. Solo misure locali, nessuna chiave."""
    iface=default_interface()
    if iface and (iface.startswith("wl") or wifi()):
        ssid=None
        for cmd in (["iwgetid","-r"],["nmcli","-t","-f","active,ssid","dev","wifi"]):
            try:
                out=subprocess.run(cmd,capture_output=True,text=True,timeout=5).stdout.strip()
                if cmd[0]=="iwgetid" and out: ssid=out; break
                for line in out.splitlines():
                    if line.startswith("yes:"): ssid=line[4:].strip(); break
                if ssid: break
            except Exception: pass
        return {"type":"wifi","interface":iface,"ssid":ssid,
                "name":ssid or "Wi-Fi (nome non rilevato)"}
    if iface:
        return {"type":"ethernet","interface":iface,"ssid":None,"name":"cavo Ethernet"}
    return {"type":"sconosciuta","interface":None,"ssid":None,"name":"non rilevata"}
def measure(cfg):
    gw=gateway()
    return {"connection":connection_name(),"gateway":gw,"ping_gateway":ping(gw) if gw else None,
            "ping_internet":ping(cfg["network"].get("internet_host","1.1.1.1")),
            "dns_ms":dns_time(),"devices":devices(),"wifi":wifi(),
            "interfaces":interface_traffic(),"health":health()}

def local_ip():
    try:
        s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        s.connect(("1.1.1.1",80)); ip=s.getsockname()[0]; s.close(); return ip
    except Exception: return None
def dhcp_server():
    """DHCP server that gave this Pi its address, from local lease data.
    Tries NetworkManager, then dhclient/systemd-networkd lease files."""
    try:
        r=subprocess.run(["nmcli","-t","-f","DHCP4.OPTION","device","show"],
                         capture_output=True,text=True,timeout=5)
        for line in r.stdout.splitlines():
            if "dhcp_server_identifier" in line:
                return line.rsplit("=",1)[-1].strip().split()[-1]
    except Exception: pass
    import glob,re
    for pattern in ("/var/lib/dhcp/dhclient*.leases","/var/lib/dhcpcd/*.lease",
                    "/run/systemd/netif/leases/*"):
        for path in sorted(glob.glob(pattern)):
            try: text=open(path,errors="ignore").read()
            except OSError: continue
            m=re.findall(r"dhcp-server-identifier\s+([0-9.]+)",text) or \
              re.findall(r"SERVER_ADDRESS=([0-9.]+)",text) or \
              re.findall(r"dhcp_server_identifier=([0-9.]+)",text)
            if m: return m[-1]
    return None

def dns_servers():
    """DNS servers actually in use, from /etc/resolv.conf."""
    servers=[]
    try:
        for line in open("/etc/resolv.conf",errors="ignore"):
            parts=line.split()
            if len(parts)>=2 and parts[0]=="nameserver" and parts[1] not in servers:
                servers.append(parts[1])
    except OSError: pass
    return servers

def scan_lan():
    """Active scan of the local /24: parallel ping sweep, then ARP table.
    No extra packages needed. Devices that ignore ping but answer ARP
    still appear. Names come from reverse DNS when the router provides it."""
    import concurrent.futures
    me=local_ip(); gw=gateway()
    if not me: return {"subnet":None,"devices":[],"me":None,"gateway":gw}
    base=".".join(me.split(".")[:3]); subnet=base+".0/24"
    def probe(i):
        ip="%s.%d"%(base,i)
        try:
            r=subprocess.run(["ping","-c","1","-W","1",ip],capture_output=True,timeout=3)
            return ip if r.returncode==0 else None
        except Exception: return None
    alive=set()
    with concurrent.futures.ThreadPoolExecutor(max_workers=64) as ex:
        for ip in ex.map(probe,range(1,255)):
            if ip: alive.add(ip)
    found={d["ip"]:d for d in devices()}
    for ip in alive: found.setdefault(ip,{"ip":ip,"mac":"","interface":""})
    result=[]
    for ip in sorted(found,key=lambda x:[int(i) for i in x.split(".")]):
        d=found[ip]; name=""
        if not name:
            try: name=socket.gethostbyaddr(ip)[0]
            except Exception: name=""
        role="questo Raspberry" if ip==me else "router" if ip==gw else ""
        result.append({"ip":ip,"mac":d.get("mac",""),"name":name,"role":role,
                       "responds":ip in alive})
    return {"subnet":subnet,"devices":result,"me":me,"gateway":gw,"dhcp":dhcp_server(),"dns":dns_servers()}

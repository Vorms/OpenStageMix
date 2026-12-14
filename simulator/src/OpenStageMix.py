#!/usr/bin/env python3
"""OpenStageMix • Banc RTP/L24 pour développer un récepteur AES67, Python 3.9+.
Exemples (Windows : remplacer python3 par py) :
 python3 OpenStageMix.py --ip 192.168.1.20
 python3 OpenStageMix.py --ip 192.168.1.20 --check
 python3 OpenStageMix.py --ip 192.168.1.20 --channels 2 --solo 1
Utiliser l'IPv4 locale de la carte Ethernet du PC. Réseau isolé possible :
PC 192.168.1.20/24, ESP32 192.168.1.21/24. Autoriser UDP sur réseau privé.
Sur l'ESP32, rejoindre les groupes IGMP indiqués et écouter UDP 5004.
Le port est identique pour tous les groupes. SSRC 0x4F530001, 0x4F530002...
RTP V2, PT 96, en-tête 12 octets en ordre réseau, séquence 16 bits,
timestamp 32 bits commun aux groupes (+48/ms), SSRC 32 bits. Les compteurs
rebouclent. Puis 48 trames de N canaux entrelacés signés 24 bits big-endian.
Offset de l'échantillon i du canal local c (indices depuis zéro) : 12+3*(i*N+c).
Horloge locale libre, sans PTP, SAP ni RTCP. Le SDP local sert au débogage.
Ne pas utiliser comme référence de latence ou de conformité AES67.
Pour un test de pertes, ajouter --drop 100 à l'émetteur. Ctrl+C pour arrêter.
Commencer volume casque au minimum. --mode silence pour tester sans son.
"""
import argparse, math, secrets, socket, struct, time, sys
from pathlib import Path

NS = 1_000_000
HEADER = struct.Struct('!BBHII')
BASE = 0x4F530001

def blocks(start, n, opt):
    # Période commune de 10 ms. Aucune trigonométrie pendant l'émission.
    amp = 8388607 * 10**(opt.db / 20)
    def sample(i, ch):
        if opt.mode == 'silence' or opt.solo not in (0, ch):
            return 0
        return round(amp * math.sin(math.tau * (ch+3) * i / 480))
    return [b''.join(sample(i,c).to_bytes(3,'big',signed=True)
                     for i in range(k*48,k*48+48)
                     for c in range(start,start+n)) for k in range(10)]

def send(opt, flows):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.bind((opt.ip,0))
        s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(opt.ip))
        s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,1)
        s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_LOOP,1)
        data=[]
        for j,(group,n) in enumerate(flows):
            data.append((blocks(8*j+1,n,opt), (group,opt.port), secrets.randbits(16)))
            lines=['v=0',f'o=- {time.time_ns()} 1 IN IP4 {opt.ip}',f's=OpenStageMix {j+1}',
                   f'c=IN IP4 {group}/1','t=0 0',f'm=audio {opt.port} RTP/AVP 96',
                   f'a=rtpmap:96 L24/48000/{n}','a=ptime:1','a=sendonly']
            try:
                Path(f'OpenStageMix_{j+1}.sdp').write_bytes(('\r\n'.join(lines)+'\r\n').encode())
            except OSError as e:
                print('SDP non écrit :',e)
        ts=secrets.randbits(32)
        clock=time.perf_counter_ns
        zero=clock()+10*NS
        k=skipped=lost=sent=delayed=0
        print('Émission active. Ctrl+C pour arrêter.',flush=True)
        try:
            while not opt.seconds or k<opt.seconds*1000:
                due=zero+k*NS
                left=due-clock()
                if left>250000:
                    time.sleep((left-200000)/1e9)
                while clock()<due:
                    pass
                # Éviter une rafale de rattrapage après une pause du système.
                late=(clock()-due)//NS
                delayed+=late>0
                if late<=5:
                    late=0
                k+=late
                skipped+=late
                if opt.seconds and k>=opt.seconds*1000:
                    break
                if opt.drop and k%opt.drop==opt.drop//2:
                    lost+=1
                else:
                    for j,(pcm,dest,seq) in enumerate(data):
                        h=HEADER.pack(128,96,(seq+k)&65535,(ts+48*k)&0xffffffff,BASE+j)
                        s.sendto(h+pcm[k%10],dest)
                        sent+=1
                k+=1
        finally:
            print(f'{sent} paquets envoyés, {delayed} intervalles en retard ≥1 ms, {skipped} ms sautées par retard, {lost} ms omises volontairement.')

def check(opt,flows):
    # Un socket pour tous les groupes, filtrage par SSRC de ce générateur.
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        s.bind(('',opt.port))
        for group,n in flows:
            s.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                         socket.inet_aton(group)+socket.inet_aton(opt.ip))
        s.settimeout(.2)
        stats=[[0,0,0,0] for _ in flows]
        last={}
        begin=time.monotonic()
        report=begin+1
        print('Écoute des flux OpenStageMix...',flush=True)
        while True:
            try:
                packet,source=s.recvfrom(65535)
            except socket.timeout:
                packet=b''
            if len(packet)>=12:
                v,pt,seq,ts,ssrc=HEADER.unpack_from(packet)
                j=ssrc-BASE
                if 0<=j<len(flows):
                    st=stats[j]
                    if (v,pt,len(packet))!=(128,96,12+144*flows[j][1]):
                        st[3]+=1
                    else:
                        st[0]+=1
                        if j in last:
                            a,b=last[j]
                            d=(seq-a)&65535
                            if 0<d<32768:
                                st[1]+=d-1
                                st[2]+=((ts-b)&0xffffffff)!=48*d
                            else:
                                st[3]+=1
                                continue
                        last[j]=(seq,ts)
            now=time.monotonic()
            end=opt.seconds and now-begin>=opt.seconds
            if now>=report or end:
                for j,(count,gaps,bad,err) in enumerate(stats):
                    print(f'Flux {j+1} : {count} reçus, {gaps} manquants, {bad} erreurs timestamp, {err} invalides ou hors ordre',flush=True)
                report=now+1
            if end:
                return

def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--ip',required=True,help='IPv4 locale de la carte réseau')
    p.add_argument('--channels',type=int,choices=range(1,33),default=16,metavar='1..32')
    p.add_argument('--port',type=int,default=5004)
    p.add_argument('--mode',choices=['tone','silence'],default='tone')
    p.add_argument('--db',type=float,default=-30,help='Niveau crête en dBFS, -90 à -12')
    p.add_argument('--solo',type=int,default=0,help='Canal à isoler, 0 pour tous')
    p.add_argument('--seconds',type=int,default=0,help='Durée, 0 pour une durée illimitée')
    p.add_argument('--drop',type=int,default=0,help='Omettre un paquet sur N par flux')
    p.add_argument('--check',action='store_true',help='Récepteur de contrôle')
    a=p.parse_args()
    socket.inet_pton(socket.AF_INET,a.ip)
    if not (0<=a.solo<=a.channels and -90<=a.db<=-12 and 0<a.port<=65535
            and a.seconds>=0 and (a.drop==0 or a.drop>=2)):
        p.error('Paramètre hors limites')
    flows=[]
    for i in range(0,a.channels,8):
        n=min(8,a.channels-i)
        group=f'239.69.0.{i//8+1}'
        flows.append((group,n))
        print(f'{group}:{a.port}  canaux {i+1} à {i+n}  {12+144*n} octets UDP utiles')
    if not a.check and a.mode=='tone':
        print('Sinusoïdes de mesure : canal C = 300 + 100 × C Hz, niveau',a.db,'dBFS')
    (check if a.check else send)(a,flows)

if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except OSError as e:
        sys.exit(f'Erreur réseau ou système : {e}. Vérifier --ip et le port.')

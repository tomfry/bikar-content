import heapq, math, array
from dem import *
c0,r0,w,h=STRIP
G=array.array('f')
for j in range(r0,r0+h): G.extend(row(j)[c0:c0+w])
lo=min(G); hi=max(G)
def z(i,j): return G[j*w+i]
MOVES=[(dx,dy,math.hypot(dx,dy)*20) for dx in range(-2,3) for dy in range(-2,3) if (dx,dy)!=(0,0) and math.gcd(abs(dx),abs(dy))==1]
def path_free(a,b,target=0.08,limit=0.20):
    """Least-effort road from a to b: every 20 m step's own gradient under `limit`, steps steeper than `target` cost more."""
    start=a; goal=b; dist={start:0}; prev={}; pq=[(0,0,start)]
    while pq:
        _,d,u=heapq.heappop(pq)
        if u==goal: break
        if d>dist.get(u,1e18): continue
        for dx,dy,L in MOVES:
            v=(u[0]+dx,u[1]+dy)
            if not(2<=v[0]<w-2 and 2<=v[1]<h-2): continue
            g=abs(z(*v)-z(*u))/L
            if g>limit: continue
            # the ground across the road too: a road on a 60% side slope is a ledge, dearer to build
            nx,ny=-dy,dx; side=abs(z(u[0]+(1 if nx>0 else -1 if nx<0 else 0),u[1]+(1 if ny>0 else -1 if ny<0 else 0))-z(*u))/20
            c=L*(1+ (g/target)**2*1.5 + min(side,1.0)*1.2)
            nd=d+c
            if nd<dist.get(v,1e18):
                dist[v]=nd; prev[v]=u; heapq.heappush(pq,(nd+math.hypot(v[0]-goal[0],v[1]-goal[1])*20,nd,v))
    if goal not in prev and goal!=start: return None
    p=[goal]
    while p[-1]!=start: p.append(prev[p[-1]])
    return p[::-1]
HAIRPIN=400.0   # metres of road a hairpin costs as much as: a road climbs a wall in a few long switchbacks
def path(a,b,target=0.08,limit=0.20,margin=70):
    """Least-effort road from a to b, as `path` but every turn costs too (its search remembers the way each post was
    entered), so it climbs a wall in a few long switchbacks rather than zigzags no road is built as. Searched inside
    the box round a and b, `margin` posts wider."""
    x0=max(min(a[0],b[0])-margin,2); x1=min(max(a[0],b[0])+margin,w-3)
    y0=max(min(a[1],b[1])-margin,2); y1=min(max(a[1],b[1])+margin,h-3)
    heads=[math.atan2(dy,dx) for dx,dy,_ in MOVES]
    turn=[[0.0]*len(MOVES) for _ in MOVES]
    for i in range(len(MOVES)):
        for j in range(len(MOVES)):
            t=abs((heads[j]-heads[i]+math.pi)%(2*math.pi)-math.pi)
            turn[i][j]=120*(t/math.pi)**2+(HAIRPIN if t>math.radians(100) else 0)
    side={}
    for k,(dx,dy,L) in enumerate(MOVES):
        n=math.hypot(dx,dy); side[k]=(-dy/n,dx/n)
    start=(a[0],a[1],-1); dist={start:0}; prev={}; pq=[(0,0,start)]; end=None
    while pq:
        _,d,u=heapq.heappop(pq)
        if d>dist.get(u,1e18): continue
        if (u[0],u[1])==b: end=u; break
        zu=z(u[0],u[1])
        for k,(dx,dy,L) in enumerate(MOVES):
            vx=u[0]+dx; vy=u[1]+dy
            if not(x0<=vx<=x1 and y0<=vy<=y1): continue
            g=abs(z(vx,vy)-zu)/L
            if g>limit: continue
            sx,sy=side[k]; sl=abs(z(int(round(u[0]+sx)),int(round(u[1]+sy)))-zu)/20
            c=L*(1+(g/target)**2*1.5+min(sl,1.0)*1.2)+(turn[u[2]][k] if u[2]>=0 else 0)
            v=(vx,vy,k); nd=d+c
            if nd<dist.get(v,1e18):
                dist[v]=nd; prev[v]=u; heapq.heappush(pq,(nd+math.hypot(vx-b[0],vy-b[1])*20,nd,v))
    if end is None: return None
    p=[end]
    while p[-1]!=start: p.append(prev[p[-1]])
    return [(q[0],q[1]) for q in p[::-1]]
def smooth(pts,n=3):
    p=[(float(x),float(y)) for x,y in pts]
    for _ in range(n):
        q=[p[0]]
        for i in range(1,len(p)-1): q.append(((p[i-1][0]+2*p[i][0]+p[i+1][0])/4,(p[i-1][1]+2*p[i][1]+p[i+1][1])/4))
        q.append(p[-1]); p=q
    return p
def thin(p,tol=1.2):
    """Douglas-Peucker: the line's corners, dropping points within `tol` posts of the line between their neighbours."""
    if len(p)<3: return list(p)
    (ax,ay),(bx,by)=p[0],p[-1]; L=math.hypot(bx-ax,by-ay) or 1e-9
    k,d=max(((i,abs((bx-ax)*(ay-q[1])-(ax-q[0])*(by-ay))/L) for i,q in enumerate(p[1:-1],1)),key=lambda t:t[1])
    if d<=tol: return [p[0],p[-1]]
    return thin(p[:k+1],tol)[:-1]+thin(p[k:],tol)
def rounded(p,passes=3):
    """Chaikin's corner cutting on a closed line: every corner becomes a curve."""
    p=list(p[:-1])
    for _ in range(passes):
        q=[]
        for i in range(len(p)):
            a=p[i]; b=p[(i+1)%len(p)]
            q.append((a[0]*0.75+b[0]*0.25,a[1]*0.75+b[1]*0.25)); q.append((a[0]*0.25+b[0]*0.75,a[1]*0.25+b[1]*0.75))
        p=q
    return p+[p[0]]
def even(p,step=1.0):
    """The line at even steps (posts)."""
    out=[p[0]]; need=step
    for a,b in zip(p,p[1:]):
        L=math.hypot(b[0]-a[0],b[1]-a[1]); t=0
        while L-t>=need:
            t+=need; out.append((a[0]+(b[0]-a[0])*t/L,a[1]+(b[1]-a[1])*t/L)); need=step
        need-=L-t
    # The last point closes the line: not twice, where a step happened to land on it.
    if math.hypot(out[-1][0]-p[-1][0],out[-1][1]-p[-1][1])<step*0.25: out[-1]=p[-1]
    else: out.append(p[-1])
    return out
def zf(x,y):
    i=int(x); j=int(y); fx=x-i; fy=y-j
    return (z(i,j)*(1-fx)+z(i+1,j)*fx)*(1-fy)+(z(i,j+1)*(1-fx)+z(i+1,j+1)*fx)*fy
def loop(wps,**k):
    out=[]
    for a,b in zip(wps,wps[1:]+wps[:1]):
        seg=path(a,b,**k)
        if seg is None: raise SystemExit(f'no road from {a} to {b}')
        out+=seg[:-1]
    out.append(out[0])
    # A loop's two ends are one point, and thinning measures from the line between a path's ends: so it's thinned as
    # two halves, split at the point furthest from the start (which keeps the start line where it was put).
    far=max(range(len(out)),key=lambda i: math.hypot(out[i][0]-out[0][0],out[i][1]-out[0][1]))
    return even(rounded(thin(out[:far+1])[:-1]+thin(out[far:])))
def profile(p):
    d=0; prof=[(0,zf(*p[0]))]
    for a,b in zip(p,p[1:]):
        d+=math.hypot(b[0]-a[0],b[1]-a[1])*20; prof.append((d,zf(*b)))
    return prof
def graded(p,limit=0.18,window=4):
    """The road's own profile: the ground's along it, evened out over 150 m or so (a road is cut and filled, it doesn't
    follow every rock), and no steeper than `limit` anywhere. The loop closes."""
    pr=profile(p); n=len(pr)-1; e=[pr[i][1] for i in range(n)]; ds=[pr[i+1][0]-pr[i][0] for i in range(n)]
    for _ in range(3):
        e=[sum(e[(i+k)%n] for k in range(-window,window+1))/(2*window+1) for i in range(n)]
    for _ in range(20000):
        worst=0
        for i in range(n):
            j=(i+1)%n; g=(e[j]-e[i])/ds[i]
            if abs(g)>limit+1e-4:
                over=(abs(g)-limit)*ds[i]/2*(1 if g>0 else -1); e[i]+=over; e[j]-=over; worst=max(worst,abs(g))
        if worst==0: break
    else: raise SystemExit('the profile would not come under %.0f%%' % (limit*100))
    return [(pr[i][0],e[i]) for i in range(n)]+[(pr[n][0],e[0])]
def stats(name,p):
    pr=graded(p); L=pr[-1][0]; up=sum(max(b[1]-a[1],0) for a,b in zip(pr,pr[1:]))
    gs=[]; i=0
    for k in range(len(pr)):
        while pr[k][0]-pr[i][0]>100: i+=1
        if pr[k][0]-pr[i][0]>60: gs.append((pr[k][1]-pr[i][1])/(pr[k][0]-pr[i][0])*100)
    cut=max(abs(a[1]-b[1]) for a,b in zip(pr,profile(p)))
    share=lambda lo_,hi_: 100*sum(1 for g in gs if lo_<=abs(g)<hi_)/len(gs)
    print(f'{name}: {L/1000:.1f} km, +{up:.0f} m, low {min(e for _,e in pr)-lo:.0f} m to high {max(e for _,e in pr)-lo:.0f} m above the floor; steepest 100 m: {max(gs):.1f}% up, {min(gs):.1f}% down; under 4%: {share(0,4):.0f}%, 4-8%: {share(4,8):.0f}%, 8-12%: {share(8,12):.0f}%, 12-20%: {share(12,21):.0f}% of the lap; deepest cut or fill {cut:.0f} m')
    return pr

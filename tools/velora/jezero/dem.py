"""Jezero crater's elevation: the USGS "Mars 2020 Science Investigation CTX DEM Mosaic",
20 m a post. Plain Python, nothing to install. The file isn't in the repository (90 MB): fetch it once into
~/Library/Caches/bikar-mars (or the folder BIKAR_MARS_DATA names) from
https://asc-pds-services.s3.us-west-2.amazonaws.com/mosaic/mars2020_trn/CTX/ScienceInvestigationMaps_JPL/M20_JezeroCrater_CTXDEM_20m.tif
"""
import struct, array, math, zlib, sys, os
from tiffinfo import info
DATA=os.environ.get('BIKAR_MARS_DATA') or os.path.expanduser('~/Library/Caches/bikar-mars')
OUT=os.environ.get('BIKAR_MARS_OUT') or DATA
P=os.path.join(DATA,'M20_JezeroCrater_CTXDEM_20m.tif')
# The strip of it that is Velora's Mars: latitude 18.415 to 18.525 N, longitude 77.235 to 77.465 E.
STRIP=(667,2267,647,326)   # the file's column and row of its top-left post, and its size in posts
bo,T=info(P); W=T[256][0]; H=T[257][0]; OFF=T[273]; X0=T[33922][3]; Y0=T[33922][4]; PX=20.0
R=3396190.0; TS=math.radians(18.4663); NODATA=-3.0e38
_f=open(P,'rb')
def row(j):
    _f.seek(OFF[j]); a=array.array('f'); a.frombytes(_f.read(W*4))
    if bo=='>': a.byteswap()
    return a
def colrow(lat,lon):
    x=R*math.cos(TS)*math.radians(lon); y=R*math.radians(lat)
    return (x-X0)/PX, (Y0-y)/PX
def latlon(c,r):
    return math.degrees((Y0-r*PX)/R), math.degrees((X0+c*PX)/(R*math.cos(TS)))
def png(path,w,h,rgb):
    raw=b''.join(b'\x00'+bytes(rgb[j*w*3:(j+1)*w*3]) for j in range(h))
    def ch(t,d): return struct.pack('>I',len(d))+t+d+struct.pack('>I',zlib.crc32(t+d)&0xffffffff)
    open(path,'wb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+ch(b'IDAT',zlib.compress(raw,6))+ch(b'IEND',b''))
def ramp(t):
    # low: dark brown; mid: rust; high: pale sand
    stops=[(0,(40,22,18)),(0.35,(120,58,34)),(0.65,(186,110,62)),(0.85,(224,176,120)),(1,(250,236,210))]
    for (a,ca),(b,cb) in zip(stops,stops[1:]):
        if t<=b:
            k=(t-a)/(b-a) if b>a else 0; return tuple(ca[i]+(cb[i]-ca[i])*k for i in range(3))
    return stops[-1][1]
def shade(grid,w,h,cell,lo,hi,marks=[]):
    out=bytearray(w*h*3)
    for j in range(h):
        for i in range(w):
            z=grid[j*w+i]
            if z<-1e30: continue
            zl=grid[j*w+max(i-1,0)]; zr=grid[j*w+min(i+1,w-1)]; zu=grid[max(j-1,0)*w+i]; zd=grid[min(j+1,h-1)*w+i]
            if min(zl,zr,zu,zd)<-1e30: zl=zr=zu=zd=z
            dx=(zr-zl)/(2*cell); dy=(zd-zu)/(2*cell)
            l=max(0.25,min(1.6,1.0-2.2*(dx*0.7+dy*-0.7)))   # light from the north-west
            c=ramp(min(max((z-lo)/(hi-lo),0),1))
            for k in range(3): out[(j*w+i)*3+k]=int(min(255,c[k]*l))
    for (i,j,col) in marks:
        for dj in range(-3,4):
            for di in range(-3,4):
                if 0<=i+di<w and 0<=j+dj<h and (abs(di)==3 or abs(dj)==3 or (di==0 and dj==0)):
                    out[((j+dj)*w+i+di)*3:((j+dj)*w+i+di)*3+3]=bytes(col)
    return out

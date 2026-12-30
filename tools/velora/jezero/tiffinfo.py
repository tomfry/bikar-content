import struct, sys
def info(path):
    f=open(path,'rb'); h=f.read(8); bo='<' if h[:2]==b'II' else '>'
    magic=struct.unpack(bo+'H',h[2:4])[0]; big=magic==43
    if big: f.seek(8); off=struct.unpack(bo+'Q',f.read(8))[0]
    else: off=struct.unpack(bo+'I',h[4:8])[0]
    f.seek(off); n=struct.unpack(bo+('Q' if big else 'H'),f.read(8 if big else 2))[0]
    tags={}; sz={1:1,2:1,3:2,4:4,5:8,6:1,7:1,8:2,9:4,10:8,11:4,12:8,16:8,17:8}; fm={1:'B',2:'c',3:'H',4:'I',5:'II',6:'b',7:'B',8:'h',9:'i',10:'ii',11:'f',12:'d',16:'Q',17:'q'}
    ents=[f.read(20 if big else 12) for _ in range(n)]
    for e in ents:
        tag,typ=struct.unpack(bo+'HH',e[:4]); cnt=struct.unpack(bo+('Q' if big else 'I'),e[4:12 if big else 8])[0]
        val=e[12:] if big else e[8:]; total=sz[typ]*cnt
        if total>len(val): f.seek(struct.unpack(bo+('Q' if big else 'I'),val)[0]); data=f.read(total)
        else: data=val[:total]
        if typ==2: v=data.decode('latin1').rstrip('\0')
        else: v=struct.unpack(bo+fm[typ]*cnt,data) if typ not in(5,10) else struct.unpack(bo+fm[typ]*cnt,data)
        tags[tag]=v
    return bo,tags
if __name__=='__main__':
    bo,t=info(sys.argv[1])
    for k,v in sorted(t.items()):
        s=str(v); print(k, s[:300]+(' …(%d)'%len(v) if len(s)>300 else ''))

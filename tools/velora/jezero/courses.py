from route import *
import json, os
KODIAK=(488,251)   # the butte off the delta front: 70 m proud of the floor, about 200 m across
# From the landing site west along the floor, close under Kodiak's north side, up the delta front, round the delta
# top's crater and down to the floor again.
DELTA=[(607,238),(530,246),(490,240),(452,222),(440,178),(385,150),(372,112),(420,80),(520,100),(600,150)]
RIM=[(607,238),(455,185),(395,165),(330,72),(240,82),(165,95),(125,125),(107,163),(118,225),(190,250),(300,240),(420,225),(520,250)]
d=loop(DELTA,target=0.07,limit=0.20); r=loop(RIM,target=0.09,limit=0.20)
pd=stats('Jezero Delta',d); pr=stats('Jezero Rim',r)
json.dump({'delta':d,'rim':r},open(os.path.join(OUT,'courses.json'),'w'))
# picture: strip at 2x with the two roads
W2=w*2; H2=h*2; big=array.array('f',[0])*(W2*H2)
for j in range(H2):
    for i in range(W2): big[j*W2+i]=G[(j//2)*w+i//2]
img=shade(big,W2,H2,10,lo,hi)
def draw(p,col):
    for (x,y),(x2,y2) in zip(p,p[1:]):
        n=int(max(abs(x2-x),abs(y2-y))*2*2)+1
        for k in range(n+1):
            px=int((x+(x2-x)*k/n)*2); py=int((y+(y2-y)*k/n)*2)
            for dx in (-1,0,1):
                for dy in (-1,0,1):
                    if 0<=px+dx<W2 and 0<=py+dy<H2: img[((py+dy)*W2+px+dx)*3:((py+dy)*W2+px+dx)*3+3]=bytes(col)
draw(r,(255,230,60)); draw(d,(60,240,255))
png(os.path.join(OUT,'courses.png'),W2,H2,img)
# profiles picture
PW,PH=1300,520; im=bytearray([18,16,22]*(PW*PH))
def plot(pr,y0,col,title_h):
    L=pr[-1][0]
    for k in range(len(pr)-1):
        x=int(20+pr[k][0]/L*(PW-40)); e=pr[k][1]-lo; top=int(y0-e/800*title_h)
        for yy in range(top,y0):
            im[(yy*PW+x)*3:(yy*PW+x)*3+3]=bytes(col)
plot(pd,240,(60,240,255),200); plot(pr,500,(255,230,60),220)
png(os.path.join(OUT,'profiles.png'),PW,PH,im)

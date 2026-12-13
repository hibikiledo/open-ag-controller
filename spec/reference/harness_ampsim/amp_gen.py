import subprocess, json, random, struct, sys
out_vec, out_tab = sys.argv[1], sys.argv[2]
rng=[(0,1)]+[(0,100)]*6+[(0,127)]
base=[0,50,50,50,50,50,0,64]
cases=[]  # (kind, dbvals, dirty, force, ack)
def add(kind,p,dirty=0,force=1,ack=0,raw=False): cases.append((kind,[x if raw else x*1000 for x in p],dirty,force,ack))
presets=[("preset E. Guitar/Clean",[1,50,49,30,50,40,15,85]),("preset E. Guitar/Crunch",[0,39,49,62,23,49,17,44]),("preset E. Guitar/Distortion",[0,90,50,36,62,20,17,42]),("model defaults",base)]
for n,p in presets: add(n,p)
for i,(lo,hi) in enumerate(rng):
    for v in range(lo,hi+1):
        p=list(base); p[i]=v; add("sweep %d"%i,p)
for p in ([0]*8,[1,100,100,100,100,100,100,127],[1,0,0,0,100,0,0,0],[0,100,0,100,100,0,100,1],[1,1,1,1,99,1,99,126],[0,0,100,0,0,100,0,127]): add("edge",p)
random.seed(20261213)
for _ in range(400): add("random",[random.randint(lo,hi) for lo,hi in rng])
# dirty-flag behaviour (force=0)
p=[1,50,49,30,50,40,15,85]
for dm in [0,1,2,4,8,16,32,64,128,24,48,0x38,0x81,0x42,0xff]: add("dirty mask",p,dm,0)
add("ack lost",p,0xff,0,1); add("invalid ack",p,0xff,0,2); add("ack lost forced",p,0,1,1)
# DB integer rounding / clamping
for v in ([499,50499,49500,30501,-400,-1600,100499,127400],[500,-500,-501,100500,250000,99500,-100000,128000],[1499,1,999,1500,2500,3499,73500,500],[2000000,68750,1,0,0,0,0,-1]): add("db rounding/clamp",v,0,1,0,raw=True)
inp=''.join(' '.join(map(str,c[1]))+' %d %d %d\n'%(c[2],c[3],c[4]) for c in cases)
res=subprocess.run(['./amp_sync'],input=inp,capture_output=True,text=True).stdout.splitlines()
assert len(res)==len(cases)
VAR=[0x0a,0x0c,0x0e]+list(range(0x10,0x1c,2))+list(range(0x26,0x4a,2))+[0x54,0x56,0x58,0x5a,0x82,0xb8]
vecs=[]; const=None
for c,l in zip(cases,res):
    r=json.loads(l); w=struct.unpack('<385H',bytes.fromhex(r['spr2']))
    cw=[None if 2*i in VAR else w[i] for i in range(385)]
    if const is None: const=cw
    assert const==cw, c
    vecs.append({"kind":c[0],"db":r['db'],"dirty":r['dirty'],"force":r['force'],"ack":r['ack'],"params":r['params'],"ret":r['ret'],
                 "fields":(None if (c[2]==0 and c[3]==0) else {"0x%02x"%o:w[o//2] for o in VAR}),"msgs":[[m[0],m[1]] for m in r['msgs']]})
json.dump({"description":"Ground truth from the ORIGINAL RASCAL::SyncThread::syncAmpSimParams (AGController 1.0.2, x86_64 under Rosetta) with only the MIDI send and ack-wait replaced by recorders. db = stored integers of parameter IDs 67..74; dirty = bit i set -> ID 67+i dirty; force = bool argument; ack: 0 ok, 1 lost, 2 invalid; params = values after (v+500)/1000 and clamping; fields = unsigned 16-bit words of SPR2_VST_MRSL2203A_PARAM by byte offset; fields is null when the function returns early (nothing dirty, not forced: struct not recomputed); msgs = [cmd, payload hex] in send order; ret = function result.","vectors":vecs},open(out_vec,'w'),indent=0)
json.dump({"description":"SPR2_VST_MRSL2203A_PARAM (385 int16) at 48 kHz: words that do not depend on user parameters (never transmitted by the app). null = parameter dependent. Index = byte offset / 2; values unsigned.","constant_words":const},open(out_tab,'w'))
print(len(vecs),"vectors")

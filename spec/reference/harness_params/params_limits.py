import struct,zlib,sys,json,os
B='/Applications/AGController.app/Contents/MacOS/AGController'
SEGS=[(0x100000000,0x2cd4000,0),(0x102cd4000,0x8000,0x2cd4000),(0x102cdc000,0x4c000,0x2cdc000)]
def off(a):
    for va,sz,fo in SEGS:
        if va<=a<va+sz: return a-va+fo
    raise SystemExit('bad addr')
data=open(B,'rb').read()
G=struct.unpack_from('<14Q',data,off(0x102cdd080)); Q=struct.unpack_from('<14Q',data,off(0x102cdd0f0))
print([hex(x) for x in G]); print([hex(x) for x in Q])
out=sys.argv[1] if len(sys.argv)>1 else None
import collections
blob=b''; index={}
for name,arr,size in (('gain',G,41*1025*4),('q',Q,1025*361*2)):
    for i,p in enumerate(arr):
        if not p: continue
        d=data[off(p):off(p)+size]
        index['%s%d'%(name,i)]=[len(blob),size]; blob+=d
        if name=='gain':
            v=struct.unpack('<%dh'%(size//2),d); lo=v[0::2]; hi=v[1::2]
            print(name,i,'lo',min(lo),max(lo),'hi',min(hi),max(hi),'neg',sum(1 for x in lo if x<0), 'z',len(zlib.compress(d,9)))
        else:
            v=struct.unpack('<%db'%size,d); lo=v[0::2]; hi=v[1::2]
            print(name,i,'lo',min(lo),max(lo),'hi',min(hi),max(hi),'neg',sum(1 for x in lo if x<0),'z',len(zlib.compress(d,9)))
z=zlib.compress(blob,9); print(len(blob),len(z))
if out:
    open(os.path.join(out,'eq_ui_limit_tables.bin.zlib'),'wb').write(z)
    json.dump({'_comment':'Index for eq_ui_limit_tables.bin.zlib (zlib stream). Raw copies of the AGController 1.0.2 UI EQ limit tables. gainN: int16 LE pairs (lo,hi) [q_index 0..40][freq_index 0..1024], gain index 0..360 = -18..+18 dB in 0.1 dB, lo<0 = no valid gain. qN: int8 pairs (lo,hi) [freq_index 0..1024][gain_index 0..360] into the 41-entry DSP Q table, lo<0 = no valid Q. N = slot in pp16bitLimitTables (gain ptr array 0x102cdd080, Q ptr array 0x102cdd0f0). Slot for (limit_set, eq_type): set0 -> [4,5,6,1,0], set1 -> [11,12,13,8,7].','tables':index,'slot':{'0':[4,5,6,1,0],'1':[11,12,13,8,7]}},open(os.path.join(out,'eq_ui_limit_tables.json'),'w'))

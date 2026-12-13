import json,sys,os
import os
H=os.environ.get('AGC_HARNESS_OUT', './harness_out/')   # folder holding the harness programs' output
out=sys.argv[1]
L=lambda n: json.load(open(H+n))
a=L('expr_attr.json'); e=L('eqnorm.json')
v={'_comment':'Ground truth captured by calling the ORIGINAL AGController 1.0.2 x86_64 code in a harness (see parts/parameter-model.md). '
 'expr_sweep[id].value/setValue: inputs "in" and outputs per ExpressionType t0..t3 (NUMBER,BOOL,STRING,Index); null = not called (out-of-range index, undefined behaviour in the original). '
 'expr_attr[id]: initial/minimum/maximum/step/scaling for the 4 types. '
 'eq_freq rows: [f,gain,q,type,ch,band,prev,ok,f_out]; eq_q: [f,gain,q,type,ch,band,ok,q_out]; eq_gain: [f,gain,q,type,ch,band,ok,gain_out]; eq_type: [f,g,q,type,ch,band,ret,f_out,g_out,q_out]. '
 'bridge_set rows: [paramId, bridgeValue, [type,freq,gain,q stored before], [.. after], [dirty flags after], RascalModelBridge::value(paramId) after] for RascalModelBridge::setValue on an otherwise zeroed DB. '
 'round_freq/round_q rows: [v, roundDown(v), roundUp(v)].',
 'expr_sweep':L('expr_sweep.json'),
 'expr_attr':{k:{n:a[k][n] for n in ('initial','minimum','maximum','step','scaling')} for k in a},
 'ratio_extra':L('ratio.json'),
 'K4':e['K4'],'round_freq':e['roundFreq'],'round_q':e['roundQ'],
 'eq_freq':e['freq'][:1500],'eq_q':e['q'][:1500],'eq_gain':e['gain'][:1500],'eq_type':e['type'][:1500],
 'bridge_set':L('bridge.json')[:3000]}
for extra in ('csv.json','scene.json','presets.json','meter.json'):
    if os.path.exists(H+extra): v[extra[:-5]]=L(extra)
os.makedirs(out,exist_ok=True)
json.dump(v,open(os.path.join(out,'params.json'),'w'),separators=(',',':'))
print(os.path.getsize(os.path.join(out,'params.json')))

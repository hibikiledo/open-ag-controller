#include "qv.h"
#include <vector>
#include <set>
// For every ParameterID: sweep Expression::value(raw, attr, type) and Expression::setValue(v, attr, type) for all 4 ExpressionTypes.
static void emit(const char* name, const std::vector<int>& in, void* x, const Attr* a, bool isSet, bool idxSafe, int lo, int hi){
  printf("  \"%s\": {\"in\": [", name);
  for(size_t i=0;i<in.size();i++) printf("%s%d", i?",":"", in[i]);
  printf("]");
  for(int t=0;t<4;t++){
    printf(",\n    \"t%d\": [", t);
    for(size_t i=0;i<in.size();i++){
      if(i) printf(",");
      if(isSet){
        if(t==3 && idxSafe && (in[i]<lo || in[i]>hi)){ printf("null"); continue; }
        int r = ((fn_set)vt(x)[3])(x, in[i], a, t); printf("%d", r);
      } else { QV v; memset(&v,0,sizeof v); ((fn_val)vt(x)[2])(&v, x, in[i], a, t); printf("%s", qv_json(v).c_str()); }
    }
    printf("]");
  }
  printf("}");
}
int main(){
  auto inst = (void*(*)())agc_sym("_ZN17RascalModelBridge8instanceEv"); inst();
  Entry* T = attr_table(); uintptr_t slide = agc_slide();
  printf("{\n");
  for(int id=0;id<82;id++){
    Entry& e=T[id]; void* x=e.a.expr; uint64_t v=(uintptr_t)vt(x)-slide-16;
    std::set<int> rawS, setS;
    for(int i=e.a.min-4;i<=e.a.max+4 && i<=e.a.min+420;i++){ rawS.insert(i); setS.insert(i); }
    for(int i=e.a.max-4;i<=e.a.max+4;i++){ rawS.insert(i); setS.insert(i); }
    for(int i=-3;i<=3;i++){ rawS.insert(i); setS.insert(i); }
    bool idxSafe=false;
    if(v==0x102cd5238 || v==0x102cd55c0){ // PEQFrequency / PEQQ: NUMBER domain is Hz*1000 / Q*1000
      idxSafe=true;
      for(int i=e.a.min;i<=e.a.max;i++){ QV q; ((fn_val)0, 0); int f=((fn_set)vt(x)[3])(x,i,&e.a,3); for(int d=-1;d<=1;d++){ rawS.insert(f+d); setS.insert(f+d);} if(i<e.a.max){ int g=((fn_set)vt(x)[3])(x,i+1,&e.a,3); rawS.insert((f+g)/2); setS.insert((f+g)/2);} }
      int ex[]={-100000,0,1,50,99,100,101,19999,25000000,100000000}; for(int k: ex){ rawS.insert(k); setS.insert(k);} 
    }
    if(v==0x102cd4f68){ // COMPRatio: raw domain is ratio*1000
      for(int i=0;i<=25000;i+=50) rawS.insert(i);
      int ex[]={999,1001,1099,1101,19999,20001,100000,-1000,2147483647}; for(int k: ex) rawS.insert(k);
      for(int i=-3;i<=20;i++) setS.insert(i);
    }
    if(v==0x102cd4fe0){ for(int i=0;i<=10000;i+=37){ rawS.insert(i); setS.insert(i);} }
    std::vector<int> raw(rawS.begin(),rawS.end()), st(setS.begin(),setS.end());
    printf(" \"%d\": {\n", id);
    emit("value", raw, x, &e.a, false, idxSafe, e.a.min, e.a.max); printf(",\n");
    emit("setValue", st, x, &e.a, true, idxSafe, e.a.min, e.a.max);
    printf("\n }%s\n", id<81?",":"");
  }
  printf("}\n");
}

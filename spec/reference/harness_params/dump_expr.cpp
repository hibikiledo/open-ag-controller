#include "qv.h"
#include <vector>
// Dumps, for every ParameterID, the attribution and the results of all virtual Expression methods.
int main(){
  auto inst = (void*(*)())agc_sym("_ZN17RascalModelBridge8instanceEv"); inst();
  Entry* T = attr_table(); uintptr_t slide = agc_slide();
  printf("{\n");
  for(int id=0;id<82;id++){
    Entry& e=T[id]; void* x=e.a.expr; 
    printf(" \"%d\": {\"scale\":%d,\"initial\":%d,\"min\":%d,\"max\":%d,\"step\":%d,\"scaling\":%d,\"vtable\":\"0x%llx\"", id,e.scale,e.a.initial,e.a.min,e.a.max,e.a.step,e.a.scaling,(unsigned long long)((uintptr_t)vt(x)-slide-16));
    const char* names[5]={"initial","minimum","maximum","scaling","step"}; int slots[5]={4,5,6,7,8};
    for(int k=0;k<5;k++){ printf(",\n   \"%s\":[",names[k]); for(int t=0;t<4;t++){ QV v; memset(&v,0,sizeof v); ((fn_attr)vt(x)[slots[k]])(&v,x,&e.a,t); printf("%s%s",t?",":"",qv_json(v).c_str()); } printf("]"); }
    printf("}%s\n", id<81?",":"");
  }
  printf("}\n");
}

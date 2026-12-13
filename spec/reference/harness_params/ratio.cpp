#include "qv.h"
int main(){
  ((void*(*)())agc_sym("_ZN17RascalModelBridge8instanceEv"))();
  Entry* T = attr_table(); Entry& e=T[7]; void* x=e.a.expr;
  int in[]={999999,999998,1000000,20000,1100};
  printf("{\"value\":[");
  for(int i=0;i<5;i++){ printf("%s[%d",i?",":"",in[i]); for(int t=0;t<4;t++){ QV v; memset(&v,0,sizeof v); ((fn_val)vt(x)[2])(&v,x,in[i],&e.a,t); printf(",%s",qv_json(v).c_str()); } printf("]"); }
  printf("],\"translate\":[");
  int tr[]={-15,-1,0,5,11,14,200,9999,999999};
  for(int i=0;i<9;i++){ printf("%s[%d",i?",":"",tr[i]); for(int t=0;t<4;t++){ QV v; memset(&v,0,sizeof v); ((fn_tr)vt(x)[9])(&v,x,tr[i],t); printf(",%s",qv_json(v).c_str()); } printf("]"); }
  printf("]}\n");
}

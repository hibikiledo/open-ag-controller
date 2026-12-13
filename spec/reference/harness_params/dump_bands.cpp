#include "qv.h"
int main(){
  auto inst = (void*(*)())agc_sym("_ZN17RascalModelBridge8instanceEv"); inst();
  uint8_t* t=(uint8_t*)agc_addr(0x102CE7660); uintptr_t slide=agc_slide();
  for(int i=0;i<34;i++){ int32_t* e=(int32_t*)(t+0x50*i); uint64_t f=*(uint64_t*)(t+0x50*i+0x40); uint64_t vtb = f; int64_t rel=(int64_t)f-(int64_t)(uintptr_t)(t+0x50*i); if(rel==0x20) vtb=*(uint64_t*)f - slide; else vtb=rel;
    printf("%2d: id=%d %d | q=%d f=%d g=%d | a=%d b=%d %d | fn_vt=%llx\n", i,e[0],e[1],e[2],e[3],e[4],e[5],e[6],e[7],(unsigned long long)vtb); }
  uint8_t* ip=(uint8_t*)agc_sym("g_psIirInitialParamTbl");
  for(int a=0;a<3;a++) for(int b=0;b<5;b++){ uint8_t* p=ip+a*0xf0+b*0x30; int32_t* q=(int32_t*)p; double* d=(double*)(p+8);
    printf("init[%d][%d]: %d %d  %g %g %g %g %g\n",a,b,q[0],q[1],d[0],d[1],d[2],d[3],d[4]); }
}

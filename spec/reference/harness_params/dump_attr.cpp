#include "agc.h"
int main(){
  agc_handle();
  // RascalModelBridge::instance()
  auto inst = (void*(*)())agc_sym("_ZN17RascalModelBridge8instanceEv");
  void* br = inst();
  uint8_t* t = (uint8_t*)agc_addr(0x102ce6940);
  uintptr_t slide = agc_slide();
  for(int i=0;i<83;i++){
    int32_t* e=(int32_t*)(t+40*i);
    uint64_t p=*(uint64_t*)(t+40*i+32);
    uint64_t vt = p? *(uint64_t*)p - slide : 0;
    printf("%d %d %d | %d %d %d %d %d %d | expr=%llx vt=%llx", i, e[0],e[1],e[2],e[3],e[4],e[5],e[6],e[7], (unsigned long long)(p?p-slide:0),(unsigned long long)vt);
    if(p){ int32_t* q=(int32_t*)p; printf(" obj: %d %d %d %d", q[2],q[3],q[4],q[5]); }
    printf("\n");
  }
}

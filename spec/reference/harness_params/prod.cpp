#include "qv.h"
int main(){
  void* pi=((void*(*)())agc_sym("_ZN13AGProductInfo8instanceEv"))();
  printf("[");
  for(int i=0;i<5;i++){ char* prod=(char*)pi+0x10+i*0x20; void* a=*(void**)(prod+0x10); void* b=*(void**)(prod+0x18);
    printf("%s[%s,%s]", i?",":"", jesc(qstr_utf8(a)).c_str(), jesc(qstr_utf8(b)).c_str()); }
  printf("]\n");
}

#include "qv.h"
#include <random>
// Ground truth for RascalModelBridge::setValue(ParameterID, int): DB before -> call -> DB after (all 82 ints) for EQ band params.
typedef void* (*fInst)();
typedef void (*fSet)(void*, int, int);
typedef int (*fVal)(void*, int);
int main(int argc,char**argv){
  ((void(*)())agc_sym("_Z18eqLimit_Initializev"))();
  void* br=((fInst)agc_sym("_ZN17RascalModelBridge8instanceEv"))();
  void* db=((fInst)agc_sym("_ZN6RASCAL17RascalParameterDB11getInstanceEv"))();
  int* vals=(int*)((char*)db+0x40); unsigned* dirty=(unsigned*)((char*)db+0x188);
  fSet set=(fSet)agc_sym("_ZN17RascalModelBridge8setValueEN11ParameterID2IDEi");
  fVal val=(fVal)agc_sym("_ZNK17RascalModelBridge5valueEN11ParameterID2IDE");
  std::mt19937 rng(777);
  static const int FQ[]={20000,21200,31500,63000,100000,125000,250000,400000,500000,1000000,2000000,4000000,8000000,10000000,12500000,16000000,18000000,19000000,20000000};
  static const int QQ[]={100,110,125,140,250,500,700,1000,1250,2000,4000,8000,10000};
  int N= argc>1? atoi(argv[1]):4000;
  printf("[");
  for(int i=0;i<N;i++){
    int ch=rng()%2, band=rng()%4; int base=(ch?39:12)+band*4; // type,freq,gain,q
    int t=rng()%5, f=FQ[rng()%19], g=((int)(rng()%361)-180)*100, q=QQ[rng()%13];
    for(int k=0;k<82;k++){ vals[k]=0; dirty[k]=0; }
    vals[base]=t*1000; vals[base+1]=f; vals[base+2]=g; vals[base+3]=q;
    int which=rng()%4, id=base+which, v;
    if(which==0) v=rng()%5; else if(which==1) v=FQ[rng()%19]; else if(which==2) v=(int)(rng()%361)-180; else v=QQ[rng()%13];
    set(br,id,v);
    printf("%s[%d,%d,[%d,%d,%d,%d],[%d,%d,%d,%d],[%u,%u,%u,%u],%d]", i?",\n":"", id, v, t*1000,f,g,q, vals[base],vals[base+1],vals[base+2],vals[base+3], dirty[base],dirty[base+1],dirty[base+2],dirty[base+3], val(br,id));
  }
  printf("]\n");
}

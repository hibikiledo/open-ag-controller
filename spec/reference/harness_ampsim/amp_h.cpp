// Ground-truth harness for the amp simulator path (VstMrsl2203A) of AGController.
// usage: amp_h [mode]   reads lines "p0 p1 p2 p3 p4 p5 p6 p7" (setParameter args) from stdin
//  mode "fresh"  : new object per line (default)
//  mode "persist": one object reused for all lines (like the app)
//  mode "data"   : fresh, additionally dump the internal MRSl2203A object (0x768 bytes) as hex
// output per line: JSON {"p":[..],"spr2":"<hex of 0x302 bytes>","recs":{"sel":[[addrOffset,[words...]],...]}}
#include "../agc.h"
#include <vector>
#include <string>
struct Holder { void* core; void* out; int p[8]; int range[16]; };
struct CArr { short* ptr; void* heap; int n; short inl[64]; };  // result of anon_100078850 (pointer, heap pointer, count, inline storage)
int main(int argc, char** argv){
  std::string mode = argc>1 ? argv[1] : "fresh";
  auto ctor = (void(*)(void*))agc_sym("_ZN12VstMrsl2203AC1Ev");
  auto setSR = (int(*)(void*, double))agc_sym("_ZN12VstMrsl2203A13setSampleRateEd");
  auto apply = (void(*)(Holder*))agc_addr(0x100078770);       // setParameter(0..7) + OutSpr2Param
  auto getrec = (CArr*(*)(CArr*, Holder*, int, int, int*))agc_addr(0x100078850);
  double sr = 48000.0; if(getenv("AMP_SR")) sr = atof(getenv("AMP_SR"));
  Holder h; memset(&h,0,sizeof h);
  auto mk = [&](){
    h.core = calloc(1,8192); h.out = malloc(8192);
    ctor(h.core); setSR(h.core, sr);
  };
  if(mode=="persist") mk();
  char line[512];
  while(fgets(line,sizeof line,stdin)){
    int p[8]; if(sscanf(line,"%d %d %d %d %d %d %d %d",p,p+1,p+2,p+3,p+4,p+5,p+6,p+7)!=8) continue;
    if(mode!="persist") mk();
    uint16_t* o=(uint16_t*)h.out; for(int i=0;i<4096;i++) o[i]=0xAAAA;
    for(int i=0;i<8;i++) h.p[i]=p[i];
    apply(&h);
    printf("{\"p\":[%d,%d,%d,%d,%d,%d,%d,%d],\"spr2\":\"",p[0],p[1],p[2],p[3],p[4],p[5],p[6],p[7]);
    unsigned char* ob=(unsigned char*)h.out; for(int i=0;i<0x302;i++) printf("%02x",ob[i]);
    // overflow check
    int last=0; for(int i=0;i<4096;i++) if(o[i]!=0xAAAA) last=i;
    printf("\",\"lastword\":%d,\"recs\":{",last);
    for(int sel=0; sel<8; sel++){
      printf("%s\"%d\":[", sel?",":"", sel);
      for(int sub=0; sub<4; sub++){
        CArr r; memset(&r,0,sizeof r); int off=-1;
        getrec(&r,&h,sel,sub,&off);
        if(!r.ptr) break;
        printf("%s[%d,[",sub?",":"",off);
        for(int i=0;i<r.n;i++) printf("%s%d", i?",":"", (int)(uint16_t)r.ptr[i]);
        printf("]]");
      }
      printf("]");
    }
    printf("}");
    if(mode=="data"){ printf(",\"data\":\""); unsigned char* cb=(unsigned char*)h.core; for(int i=0;i<0x768;i++) printf("%02x",cb[i]); printf("\""); }
    printf("}\n");
    if(mode!="persist"){ free(h.core); free(h.out); }
  }
}

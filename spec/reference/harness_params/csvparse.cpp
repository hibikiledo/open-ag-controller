#include "qv.h"
#include <string>
#include <math.h>
static std::string num(double v){ char b[64]; if(isnan(v)) return "\"nan\""; if(isinf(v)) return v>0?"\"inf\"":"\"-inf\""; snprintf(b,64,"%.17g",v); return b; }
// CSVSheet(const char* path): dump rows, cols and every cell {double value, std::string text, flag}. argv: files...
struct Cell { double v; std::string text; unsigned char flag; char pad[7]; };
int main(int argc,char**argv){
  auto ctor0=(void(*)(void*,const char*))agc_sym("_ZN8CSVSheetC1EPKc");
  auto ctorQ=(void(*)(void*,void*))agc_sym("_ZN8CSVSheetC1ER5QFile");
  auto fromUtf8=(void(*)(void**,const char*,int))dlsym(RTLD_DEFAULT,"_ZN7QString15fromUtf8_helperEPKci");
  auto qfileC=(void(*)(void*,void**))dlsym(RTLD_DEFAULT,"_ZN5QFileC1ERK7QString");
  bool useQ = getenv("QFILE")!=0; if(useQ && (!fromUtf8||!qfileC)){ fprintf(stderr,"no Qt syms\n"); return 4; }
  printf("[");
  for(int a=1;a<argc;a++){
    void* sh=calloc(1,0x100); if(useQ){ void* qs=0; fromUtf8(&qs,argv[a],(int)strlen(argv[a])); void* qf=calloc(1,64); qfileC(qf,&qs); ctorQ(sh,qf);} else ctor0(sh,argv[a]);
    unsigned rows=*(unsigned*)((char*)sh+0x28), cols=*(unsigned*)((char*)sh+0x2c); Cell** c=*(Cell***)((char*)sh+0x10); Cell** ce=*(Cell***)((char*)sh+0x18); size_t n=ce-c;
    FILE* f=fopen(argv[a],"rb"); std::string raw; int ch; while(f && (ch=fgetc(f))!=EOF) raw+=(char)ch; if(f) fclose(f);
    printf("%s{\"input\":%s,\"rows\":%u,\"cols\":%u,\"cells\":[", a>1?",\n":"", jesc(raw).c_str(), rows, cols);
    for(size_t i=0;i<n;i++){ if(!c[i]) printf("%snull",i?",":""); else printf("%s[%s,%s,%d]", i?",":"", num(c[i]->v).c_str(), jesc(c[i]->text).c_str(), c[i]->flag); }
    printf("]}");
  }
  printf("]\n");
}

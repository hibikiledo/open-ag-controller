#include "qv.h"
#include <string>
#include <random>
// SceneDataFile(type) fresh -> setParameter(key, YVariant(int)) for every key -> save. Prints the ints used. argv: type outdir filename seed
typedef void (*fCtor)(void*, unsigned, std::string, std::string);
int main(int argc,char**argv){
  unsigned type=atoi(argv[1]); std::string out=argv[2], fn=argv[3]; std::mt19937 rng(atoi(argv[4]));
  void* obj=calloc(1,0x200);
  ((fCtor)agc_sym("_ZN6RASCAL13SceneDataFileC1EjNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEES7_"))(obj,type,out,fn);
  void* sc=((void*(*)(void*))agc_sym("_ZN6RASCAL13SceneDataFile5sceneEv"))(obj);
  unsigned n=((unsigned(*)(void*))agc_sym("_ZNK6RASCAL9SceneData4sizeEv"))(sc);
  auto key=(int(*)(void*,unsigned,std::string&))agc_sym("_ZNK6RASCAL9SceneData3keyEjRNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE");
  auto setp=(int(*)(void*,const std::string&,void*))agc_sym("_ZN6RASCAL9SceneData12setParameterERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEERK8YVariant");
  auto vctor=(void(*)(void*,int))agc_sym("_ZN8YVariantC1Ei");
  printf("{\"type\":%u,\"values\":{", type);
  for(unsigned i=0;i<n;i++){ std::string k; key(sc,i,k); int v;
    switch(rng()%6){ case 0: v=0; break; case 1: v=(int)(rng()%2000001)-1000000; break; case 2: v=((int)(rng()%401)-200)*100; break; case 3: v=(int)(rng()%20000001); break; case 4: v=-(int)(rng()%1000); break; default: v=(int)(rng()%1000)*1000; }
    void* yv=calloc(1,128); vctor(yv,v); int r=setp(sc,k,yv);
    printf("%s%s:[%d,%d]", i?",":"", jesc(k).c_str(), v, r); }
  int s=((int(*)(void*))agc_sym("_ZN6RASCAL13SceneDataFile4saveEv"))(obj);
  std::string path=out+"/"+fn; FILE* f=fopen(path.c_str(),"rb"); std::string raw; int ch; while(f&&(ch=fgetc(f))!=EOF) raw+=(char)ch; if(f) fclose(f);
  printf("},\"save\":%d,\"file\":%s}\n", s, jesc(raw).c_str());
}

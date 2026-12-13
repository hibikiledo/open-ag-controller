#include "qv.h"
#include <string>
// SceneDataFile(type, dir, filename).load() -> dump name/category/modelBitmap and every key {valid, float, int32}. argv: (type dir filename)...
typedef void (*fCtor)(void*, unsigned, std::string, std::string);
int main(int argc,char**argv){
  auto key=(int(*)(void*,unsigned,std::string&))agc_sym("_ZNK6RASCAL9SceneData3keyEjRNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE");
  auto par=(int(*)(void*,const std::string&,void*))agc_sym("_ZNK6RASCAL9SceneData9parameterERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEER8YVariant");
  auto vctor=(void(*)(void*))agc_sym("_ZN8YVariantC1Ev");
  auto isv=(bool(*)(void*))agc_sym("_ZNK8YVariant7isValidEv");
  auto tof=(float(*)(void*,bool*))agc_sym("_ZNK8YVariant7toFloatEPb");
  printf("[");
  for(int a=1;a+2<argc;a+=3){
    unsigned type=atoi(argv[a]); std::string dir=argv[a+1], fn=argv[a+2];
    void* obj=calloc(1,0x200);
    ((fCtor)agc_sym("_ZN6RASCAL13SceneDataFileC1EjNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEES7_"))(obj,type,dir,fn);
    int r=((int(*)(void*))agc_sym("_ZN6RASCAL13SceneDataFile4loadEv"))(obj);
    void* sc=((void*(*)(void*))agc_sym("_ZN6RASCAL13SceneDataFile5sceneEv"))(obj);
    const std::string& nm=((const std::string&(*)(void*))agc_sym("_ZNK6RASCAL9SceneData4nameEv"))(sc);
    unsigned cat=((unsigned(*)(void*))agc_sym("_ZNK6RASCAL9SceneData8categoryEv"))(sc), mb=((unsigned(*)(void*))agc_sym("_ZNK6RASCAL9SceneData11modelBitmapEv"))(sc);
    unsigned n=((unsigned(*)(void*))agc_sym("_ZNK6RASCAL9SceneData4sizeEv"))(sc);
    std::string path=dir+"/"+fn; FILE* f=fopen(path.c_str(),"rb"); std::string raw; int ch; while(f&&(ch=fgetc(f))!=EOF) raw+=(char)ch; if(f) fclose(f);
    printf("%s{\"type\":%u,\"file\":%s,\"input\":%s,\"load\":%d,\"name\":%s,\"category\":%u,\"modelBitmap\":%u,\"params\":{", a>1?",\n":"", type, jesc(fn).c_str(), jesc(raw).c_str(), r, jesc(nm).c_str(), cat, mb);
    for(unsigned i=0;i<n;i++){ std::string k; key(sc,i,k); void* yv=calloc(1,128); vctor(yv); par(sc,k,yv); bool ok=false; bool valid=isv(yv); float fl=valid?tof(yv,&ok):0;
      printf("%s%s:", i?",":"", jesc(k).c_str()); if(valid) printf("%d",(int)fl); else printf("null"); }
    printf("}}");
  }
  printf("]\n");
}

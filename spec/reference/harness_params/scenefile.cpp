#include "qv.h"
#include <string>
// Round-trip: SceneDataFile(type, dir, filename).load(); setPath(outdir); save().  argv: type indir outdir filename
typedef void (*fCtor)(void*, unsigned, std::string, std::string);
typedef int (*fI)(void*);
typedef void (*fSetS)(void*, const std::string&);
typedef void* (*fP)(void*);
typedef unsigned (*fU)(void*);
typedef const std::string& (*fName)(void*);
int main(int argc,char**argv){
  unsigned type=atoi(argv[1]); std::string in=argv[2], out=argv[3], fn=argv[4];
  void* obj=calloc(1,0x200);
  ((fCtor)agc_sym("_ZN6RASCAL13SceneDataFileC1EjNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEES7_"))(obj,type,in,fn);
  int r=-999; if(getenv("NOLOAD")==0) r=((fI)agc_sym("_ZN6RASCAL13SceneDataFile4loadEv"))(obj);
  void* sc=((fP)agc_sym("_ZN6RASCAL13SceneDataFile5sceneEv"))(obj);
  std::string nm = sc? ((fName)agc_sym("_ZNK6RASCAL9SceneData4nameEv"))(sc) : std::string("<null>");
  unsigned cat= sc?((fU)agc_sym("_ZNK6RASCAL9SceneData8categoryEv"))(sc):0, mb= sc?((fU)agc_sym("_ZNK6RASCAL9SceneData11modelBitmapEv"))(sc):0;
  if(getenv("SETMB")&&sc) ((void(*)(void*,unsigned))agc_sym("_ZN6RASCAL9SceneData14setModelBitmapEj"))(sc,atoi(getenv("SETMB")));
  if(getenv("SETCAT")&&sc) ((void(*)(void*,unsigned))agc_sym("_ZN6RASCAL9SceneData11setCategoryEj"))(sc,atoi(getenv("SETCAT")));
  if(getenv("SETNAME")) ((fSetS)agc_sym("_ZN6RASCAL13SceneDataFile12setSceneNameERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE"))(obj,std::string(getenv("SETNAME")));
  ((fSetS)agc_sym("_ZN6RASCAL13SceneDataFile7setPathERKNSt3__112basic_stringIcNS1_11char_traitsIcEENS1_9allocatorIcEEEE"))(obj,out);
  int s=-999; if(argc<=5) s=((fI)agc_sym("_ZN6RASCAL13SceneDataFile4saveEv"))(obj);
  printf("{\"load\":%d,\"save\":%d,\"name\":%s,\"category\":%u,\"modelBitmap\":%u,\"loaded\":%d}\n", r, s, jesc(nm).c_str(), cat, mb, (int)*((unsigned char*)obj+0x38));
}

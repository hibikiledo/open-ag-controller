// Runs the ORIGINAL RASCAL::SyncThread::syncAmpSimParams(bool) with send/ack-wait replaced by recorders.
// stdin lines: v67 v68 v69 v70 v71 v72 v73 v74 dirtymask force [ackmode]   (v = stored DB ints, value*1000)
// stdout: JSON {"db":[..],"dirty":m,"force":f,"ret":r,"msgs":[[cmd,"hex"],...],"spr2":"hex"}
#include "../comp/hook.h"
int main(){
  install_hooks();
  char* th = make_thread();
  ((void(*)(void*))agc_addr(0x10007a6b0ULL))(th + 0x958);        // amp block: VstMrsl2203A + SPR2 buffer + ranges
  auto sync = (bool(*)(void*, bool))agc_sym("_ZN6RASCAL10SyncThread16syncAmpSimParamsEb");
  char line[512];
  while(fgets(line, sizeof line, stdin)){
    int v[8], dm, force, am = 0;
    if(sscanf(line, "%d %d %d %d %d %d %d %d %d %d %d", v,v+1,v+2,v+3,v+4,v+5,v+6,v+7,&dm,&force,&am) < 10) continue;
    for(int i = 0; i < 8; i++){ db_val(67+i) = v[i]; db_dirty(67+i) = (dm >> i & 1) ? 0xffffffffu : 0; }
    g_sent.clear(); g_ack_mode = am;
    unsigned char* o = *(unsigned char**)(th + 0x960);
    bool r = sync(th, force != 0);
    printf("{\"db\":[%d,%d,%d,%d,%d,%d,%d,%d],\"dirty\":%d,\"force\":%d,\"ack\":%d,\"ret\":%d,\"msgs\":[", v[0],v[1],v[2],v[3],v[4],v[5],v[6],v[7], dm, force, am, (int)r);
    for(size_t k = 0; k < g_sent.size(); k++){
      printf("%s[%u,\"", k ? "," : "", g_sent[k].cmd);
      for(unsigned char c : g_sent[k].data) printf("%02x", c);
      printf("\"]");
    }
    printf("],\"params\":[");
    for(int i = 0; i < 8; i++) printf("%s%d", i?",":"", *(int*)(th + 0x968 + 4*i));
    printf("],\"spr2\":\"");
    for(int i = 0; i < 0x302; i++) printf("%02x", o[i]);
    printf("\"}\n");
  }
}

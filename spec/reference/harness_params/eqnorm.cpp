#include "qv.h"
#include <random>
#include <math.h>
// Ground truth for the pure EQ limit helpers and the roundUp/Down helpers.
typedef bool (*fF)(double*, double, double, int, int, int, double);
typedef bool (*fQ)(double, double, double*, int, int, int);
typedef bool (*fG)(double, double*, double, int, int, int);
typedef bool (*fT)(double*, double*, double*, int, int, int);
typedef int (*fR)(int);
int main(){
  ((void(*)())agc_sym("_Z18eqLimit_Initializev"))();
  fF nF=(fF)agc_sym("_Z20normalizeEQFrequencyPddd12enFILTERTYPEiid");
  fQ nQ=(fQ)agc_sym("_Z12normalizeEQQddPd12enFILTERTYPEii");
  fG nG=(fG)agc_sym("_Z15normalizeEQGaindPdd12enFILTERTYPEii");
  fT nT=(fT)agc_sym("_Z35normalizeEQParametersFromFilterTypePdS_S_12enFILTERTYPEii");
  fR rdf=(fR)agc_sym("_ZN17RascalModelBridge13roundDownFreqEi"), ruf=(fR)agc_sym("_ZN17RascalModelBridge11roundUpFreqEi");
  fR rdq=(fR)agc_sym("_ZN17RascalModelBridge10roundDownQEi"), ruq=(fR)agc_sym("_ZN17RascalModelBridge8roundUpQEi");
  printf("{\"K4\": %.17g,\n", *(double*)agc_addr(0x102ce8578));
  int fv[]={-5,0,19999,20000,20001,21199,21200,21201,105999,106000,106001,999999,1000000,1000001,17999999,18000000,18000001,18999999,19000000,19000001,19999999,20000000,20000001,30000000};
  printf("\"roundFreq\": [");
  for(size_t i=0;i<sizeof fv/sizeof*fv;i++) printf("%s[%d,%d,%d]", i?",":"", fv[i], rdf(fv[i]), ruf(fv[i]));
  int qv[]={-5,0,99,100,101,110,111,120,124,125,126,699,700,701,1200,1249,1250,1251,7999,8000,8001,8999,9000,9001,9999,10000,10001,20000};
  printf("],\n\"roundQ\": [");
  for(size_t i=0;i<sizeof qv/sizeof*qv;i++) printf("%s[%d,%d,%d]", i?",":"", qv[i], rdq(qv[i]), ruq(qv[i]));
  printf("],\n");
  std::mt19937 rng(12345);
  auto U=[&](double a,double b){ return a+(b-a)*(rng()/4294967296.0); };
  static const double FQ[]={20,21.2,31.5,63,100,125,250,400,500,1000,2000,4000,8000,10000,12500,16000,18000,19000,20000};
  static const double QQ[]={0.1,0.11,0.125,0.14,0.25,0.5,0.7,1.0,1.25,2.0,4.0,8.0,10.0};
  auto pickF=[&](){ int m=rng()%4; if(m==0) return FQ[rng()%19]; if(m==1) return 20.0*pow(1000.0,U(0,1)); if(m==2) return U(15,22000); return (double)(int)(20.0*pow(1000.0,U(0,1))); };
  auto pickQ=[&](){ int m=rng()%3; if(m==0) return QQ[rng()%13]; if(m==1) return U(0.05,11); return 0.1*pow(100.0,U(0,1)); };
  auto pickG=[&](){ int m=rng()%3; if(m==0) return (double)((int)(rng()%361)-180)/10.0; if(m==1) return U(-19,19); return (double)((int)(rng()%37)-18); };
  printf("\"freq\": [");
  for(int i=0;i<6000;i++){ double f=pickF(), g=pickG(), q=pickQ(); int t=rng()%5, a=rng()%2, b=rng()%4; double prev=(rng()%4==0)?0.0:pickF(); double f0=f;
    bool r=nF(&f,g,q,t,a,b,prev); printf("%s[%.17g,%.17g,%.17g,%d,%d,%d,%.17g,%d,%.17g]", i?",\n":"", f0,g,q,t,a,b,prev,(int)r,f); }
  printf("],\n\"q\": [");
  for(int i=0;i<6000;i++){ double f=pickF(), g=pickG(), q=pickQ(); int t=rng()%5, a=rng()%2, b=rng()%4; double q0=q;
    bool r=nQ(f,g,&q,t,a,b); printf("%s[%.17g,%.17g,%.17g,%d,%d,%d,%d,%.17g]", i?",\n":"", f,g,q0,t,a,b,(int)r,q); }
  printf("],\n\"gain\": [");
  for(int i=0;i<6000;i++){ double f=pickF(), g=pickG(), q=pickQ(); int t=rng()%5, a=rng()%2, b=rng()%4; double g0=g;
    bool r=nG(f,&g,q,t,a,b); printf("%s[%.17g,%.17g,%.17g,%d,%d,%d,%d,%.17g]", i?",\n":"", f,g0,q,t,a,b,(int)r,g); }
  printf("],\n\"type\": [");
  for(int i=0;i<6000;i++){ double f=pickF(), g=pickG(), q=pickQ(); int t=rng()%5, a=rng()%2, b=rng()%4; double f0=f,g0=g,q0=q;
    bool r=nT(&f,&g,&q,t,a,b); printf("%s[%.17g,%.17g,%.17g,%d,%d,%d,%d,%.17g,%.17g,%.17g]", i?",\n":"", f0,g0,q0,t,a,b,(int)r,f,g,q); }
  printf("]}\n");
}

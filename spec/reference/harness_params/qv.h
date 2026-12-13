// Minimal decoding of Qt5 QVariant / QString returned by the original code (no Qt headers needed).
#pragma once
#include "agc.h"
#include <string>
struct QV { union { int i; bool b; double d; float f; void* p; long long ll; } u; uint32_t typeBits; uint32_t pad; };
static std::string qstr_utf8(void* d){
  int32_t size = ((int32_t*)d)[1]; int64_t off = *(int64_t*)((char*)d+16);
  const uint16_t* s = (const uint16_t*)((char*)d+off); std::string o;
  for(int i=0;i<size;i++){ uint32_t c=s[i];
    if(c<0x80) o+=(char)c; else if(c<0x800){ o+=(char)(0xC0|(c>>6)); o+=(char)(0x80|(c&0x3F)); }
    else { o+=(char)(0xE0|(c>>12)); o+=(char)(0x80|((c>>6)&0x3F)); o+=(char)(0x80|(c&0x3F)); } }
  return o;
}
static std::string jesc(const std::string& s){ std::string o="\""; for(unsigned char c: s){ if(c=='"'||c=='\\'){o+='\\';o+=c;} else if(c<0x20){ char b[8]; snprintf(b,8,"\\u%04x",c); o+=b;} else o+=c;} return o+"\""; }
// JSON rendering of a QVariant: int -> number, bool -> true/false, QString -> "..."; other -> {"qtype":n}
static std::string qv_json(const QV& v){
  uint32_t t = v.typeBits & 0x3fffffff; char b[64];
  if(t==2){ snprintf(b,64,"%d",v.u.i); return b; }
  if(t==3){ snprintf(b,64,"%u",(unsigned)v.u.i); return b; }
  if(t==1){ return v.u.b?"true":"false"; }
  if(t==6){ snprintf(b,64,"%.17g",v.u.d); return b; }
  if(t==38){ snprintf(b,64,"%.9g",v.u.f); return b; }
  if(t==10){ return jesc(qstr_utf8(v.u.p)); }
  snprintf(b,64,"{\"qtype\":%u}",t); return b;
}
struct Attr { int initial, min, max, step, scaling, pad; void* expr; };
struct Entry { int id; int scale; Attr a; };
static Entry* attr_table(){ return (Entry*)agc_addr(0x102ce6940); }
typedef void (*fn_val)(QV*, void*, int, const Attr*, int);      // value(raw, attr, type)
typedef int  (*fn_set)(void*, int, const Attr*, int);           // setValue(v, attr, type)
typedef void (*fn_attr)(QV*, void*, const Attr*, int);          // initial/minimum/maximum/scaling/step
typedef void (*fn_tr)(QV*, void*, int, int);                    // translate(v, type)
static void** vt(void* o){ return *(void***)o; }

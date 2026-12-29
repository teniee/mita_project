// Heavy parts of a video transformer on a processor with a matrix unit (AMX, bf16).
// All tensors that come in and go out are float32, row by row; weights are packed once per use.
#define _GNU_SOURCE
#include <immintrin.h>
#include <omp.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/syscall.h>
#include <unistd.h>
#include <math.h>
typedef uint16_t u16;
#define ALIGNED __attribute__((aligned(64)))
#define INLINE static inline __attribute__((always_inline))
static int MC=128;                       // tokens per piece of work
void set_chunk(int m){MC=m;}
int amx_init(void){return (int)syscall(SYS_arch_prctl,0x1023,18);}
static void tiles_on(void){static const uint8_t cfg[64] ALIGNED={1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0, 64,0,64,0,64,0,64,0,64,0,64,0,64,0,64,0, 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0, 16,16,16,16,16,16,16,16,0,0,0,0,0,0,0,0};_tile_loadconfig(cfg);}
// scratch memory, kept between calls, in large pages
static void* big(size_t n){n=(n+(1<<21)-1)&~(size_t)((1<<21)-1);void*p=mmap(0,n+(1<<21),PROT_READ|PROT_WRITE,MAP_PRIVATE|MAP_ANONYMOUS,-1,0);if(p==MAP_FAILED){perror("mmap");abort();}p=(void*)(((uintptr_t)p+(1<<21)-1)&~(uintptr_t)((1<<21)-1));madvise(p,n,MADV_HUGEPAGE);return p;}
void* big_alloc(size_t n){return big(n);}
#define SLOTS 8
static void* sh_p[SLOTS];static size_t sh_n[SLOTS];
static void* shared(int s,size_t n){if(sh_n[s]<n){if(sh_p[s])munmap(sh_p[s],(sh_n[s]+(1<<21)-1)&~(size_t)((1<<21)-1));sh_p[s]=big(n);sh_n[s]=n;}return sh_p[s];}
static __thread void* th_p[SLOTS];static __thread size_t th_n[SLOTS];
static void* local(int s,size_t n){if(th_n[s]<n){if(th_p[s])munmap(th_p[s],(th_n[s]+(1<<21)-1)&~(size_t)((1<<21)-1));th_p[s]=big(n);th_n[s]=n;}return th_p[s];}

INLINE void transpose16(__m512i*r){__m512i t[16];
 for(int i=0;i<16;i+=2){t[i]=_mm512_unpacklo_epi32(r[i],r[i+1]);t[i+1]=_mm512_unpackhi_epi32(r[i],r[i+1]);}
 for(int i=0;i<16;i+=4){r[i]=_mm512_unpacklo_epi64(t[i],t[i+2]);r[i+1]=_mm512_unpackhi_epi64(t[i],t[i+2]);r[i+2]=_mm512_unpacklo_epi64(t[i+1],t[i+3]);r[i+3]=_mm512_unpackhi_epi64(t[i+1],t[i+3]);}
 for(int i=0;i<16;i+=8)for(int j=0;j<4;j++){t[i+j]=_mm512_shuffle_i32x4(r[i+j],r[i+j+4],0x88);t[i+j+4]=_mm512_shuffle_i32x4(r[i+j],r[i+j+4],0xdd);}
 for(int j=0;j<8;j++){r[j]=_mm512_shuffle_i32x4(t[j],t[j+8],0x88);r[j+8]=_mm512_shuffle_i32x4(t[j],t[j+8],0xdd);}}

// weights: panels of 32 outputs, for every 32 inputs two tiles of 16 outputs
void pack_q8(const uint8_t*raw,long out,long in,u16*dst){long kb=in/32,rs=kb*34;
#pragma omp parallel for schedule(dynamic,4)
 for(long p=0;p<out/32;p++)for(int t=0;t<2;t++)for(long k=0;k<kb;k++){__m512i r[16];
  for(int n=0;n<16;n++){const uint8_t*b=raw+(p*32+t*16+n)*rs+k*34;u16 h;memcpy(&h,b,2);__m512 s=_mm512_set1_ps(_cvtsh_ss(h));_mm_prefetch((const char*)(b+34*8),_MM_HINT_T0);
   __m512 a=_mm512_mul_ps(s,_mm512_cvtepi32_ps(_mm512_cvtepi8_epi32(_mm_loadu_si128((void*)(b+2))))),c=_mm512_mul_ps(s,_mm512_cvtepi32_ps(_mm512_cvtepi8_epi32(_mm_loadu_si128((void*)(b+18)))));
   r[n]=(__m512i)_mm512_cvtne2ps_pbh(c,a);}
  transpose16(r);u16*d=dst+((p*kb+k)*2+t)*512;for(int i=0;i<16;i++)_mm512_store_si512(d+i*32,r[i]);}}
void pack_bf16(const u16*w,long out,long in,u16*dst){long kb=in/32;
#pragma omp parallel for schedule(dynamic,4)
 for(long p=0;p<out/32;p++)for(int t=0;t<2;t++)for(long k=0;k<kb;k++){__m512i r[16];for(int n=0;n<16;n++)r[n]=_mm512_loadu_si512(w+(p*32+t*16+n)*in+k*32);
  transpose16(r);u16*d=dst+((p*kb+k)*2+t)*512;for(int i=0;i<16;i++)_mm512_store_si512(d+i*32,r[i]);}}

// 32 tokens x 32 outputs; A in tiles of 16 tokens x 32 inputs, B as packed above
INLINE void kern(const u16*A0,const u16*A1,const u16*B,long kb,float*C,int add,const char*pf,int pl){
 if(add){_tile_loadd(0,C,128);_tile_loadd(1,C+512,128);_tile_loadd(2,C+16,128);_tile_loadd(3,C+528,128);}else{_tile_zero(0);_tile_zero(1);_tile_zero(2);_tile_zero(3);}
 for(long k=0;k<kb;k++){_tile_loadd(4,A0+k*512,64);_tile_loadd(6,B+k*1024,64);_tile_dpbf16ps(0,4,6);_tile_loadd(5,A1+k*512,64);_tile_dpbf16ps(1,5,6);_tile_loadd(7,B+k*1024+512,64);_tile_dpbf16ps(2,4,7);_tile_dpbf16ps(3,5,7);
  if(pf)for(int i=0;i<pl;i++)_mm_prefetch(pf+(k*pl+i)*64,_MM_HINT_T1);}
 _tile_stored(0,C,128);_tile_stored(1,C+512,128);_tile_stored(2,C+16,128);_tile_stored(3,C+528,128);}

static void packA(const float*x,long ld,int m,int mg,long kb,u16*A){for(int g=0;g<mg;g++)for(int r=0;r<16;r++){int t=g*16+r;u16*d=A+(g*kb)*512+r*32;
  if(t<m){const float*s=x+t*ld;for(long k=0;k<kb;k++)_mm512_store_si512(d+k*512,(__m512i)_mm512_cvtne2ps_pbh(_mm512_loadu_ps(s+k*32+16),_mm512_loadu_ps(s+k*32)));}
  else for(long k=0;k<kb;k++)_mm512_store_si512(d+k*512,_mm512_setzero_si512());}}
// Y (m x out) = A * W + bias ; A holds mg (even) groups of 16 tokens
static void gemm(const u16*A,int m,int mg,long kb,const u16*W,long out,const float*bias,float*Y,long ld){float C[1024] ALIGNED;long np=out/32;int gs=mg/2,pl=(32+gs-1)/gs;
 for(long p=0;p<np;p++){const u16*B=W+p*kb*1024;const char*nx=(const char*)(W+(p+1<np?p+1:0)*kb*1024);__m512 b0=bias?_mm512_loadu_ps(bias+p*32):_mm512_setzero_ps(),b1=bias?_mm512_loadu_ps(bias+p*32+16):_mm512_setzero_ps();
  for(int g=0;g<gs;g++){kern(A+g*2*kb*512,A+(g*2+1)*kb*512,B,kb,C,0,nx+(long)g*kb*pl*64,pl);int e=m-g*32;if(e>32)e=32;
   for(int r=0;r<e;r++){float*y=Y+(g*32+r)*ld+p*32;_mm512_storeu_ps(y,_mm512_add_ps(b0,_mm512_load_ps(C+r*32)));_mm512_storeu_ps(y+16,_mm512_add_ps(b1,_mm512_load_ps(C+r*32+16)));}}}}

INLINE __m512 vexp5(__m512 x){__m512 z=_mm512_mul_ps(x,_mm512_set1_ps(1.44269504f)),n=_mm512_roundscale_ps(z,8),f=_mm512_sub_ps(z,n);__m512 p=_mm512_set1_ps(1.333355815e-3f);
 p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(9.618129107e-3f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(5.550410867e-2f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(2.402265070e-1f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(6.931471806e-1f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(1.f));return _mm512_scalef_ps(p,n);}
INLINE __m512 vexp3(__m512 z){__m512 n=_mm512_roundscale_ps(z,8),f=_mm512_sub_ps(z,n);__m512 p=_mm512_fmadd_ps(_mm512_set1_ps(5.171678e-2f),f,_mm512_set1_ps(2.4261112e-1f));
 p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(6.9326098e-1f));p=_mm512_fmadd_ps(p,f,_mm512_set1_ps(9.9992807e-1f));return _mm512_scalef_ps(p,n);}   // 2^z, about 1e-4
INLINE __m512 gelu(__m512 x){__m512 u=_mm512_mul_ps(x,_mm512_fmadd_ps(_mm512_mul_ps(x,x),_mm512_set1_ps(0.044715f*0.7978845608f),_mm512_set1_ps(0.7978845608f)));
 u=_mm512_min_ps(_mm512_max_ps(u,_mm512_set1_ps(-40.f)),_mm512_set1_ps(40.f));return _mm512_div_ps(x,_mm512_add_ps(_mm512_set1_ps(1.f),vexp5(_mm512_mul_ps(u,_mm512_set1_ps(-2.f)))));}

void linear(const float*x,long N,long in,const u16*W,long out,const float*bias,float*Y){long kb=in/32;
#pragma omp parallel
 {tiles_on();
#pragma omp for schedule(dynamic,1)
  for(long c=0;c<N;c+=MC){int m=N-c<MC?N-c:MC,mg=((m+31)/32)*2;u16*A=local(0,(size_t)(MC+32)*in*2);packA(x+c*in,in,m,mg,kb,A);gemm(A,m,mg,kb,W,out,bias,Y+c*out,out);}
  _tile_release();}}

// feed-forward: out = down(gelu(up(x)))
void feedforward(const float*x,long N,long d,long h,const u16*Wu,const float*bu,const u16*Wd,const float*bd,float*Y){long kb=d/32,hb=h/32,KC=128;
#pragma omp parallel
 {tiles_on();
#pragma omp for schedule(dynamic,1)
  for(long c=0;c<N;c+=MC){int m=N-c<MC?N-c:MC,mg=((m+31)/32)*2,gs=mg/2,pl=(32+gs-1)/gs;u16*A=local(0,(size_t)(MC+32)*d*2);u16*H=local(1,(size_t)(MC+32)*h*2);float*S=local(2,(size_t)(MC+32)*d*4);float C[1024] ALIGNED;
   packA(x+c*d,d,m,mg,kb,A);
   for(long p=0;p<hb;p++){const u16*B=Wu+p*kb*1024;const char*nx=(const char*)(Wu+(p+1<hb?p+1:0)*kb*1024);__m512 b0=bu?_mm512_loadu_ps(bu+p*32):_mm512_setzero_ps(),b1=bu?_mm512_loadu_ps(bu+p*32+16):_mm512_setzero_ps();
    for(int g=0;g<gs;g++){kern(A+g*2*kb*512,A+(g*2+1)*kb*512,B,kb,C,0,nx+(long)g*kb*pl*64,pl);
     for(int r=0;r<32;r++){__m512 a=gelu(_mm512_add_ps(b0,_mm512_load_ps(C+r*32))),b=gelu(_mm512_add_ps(b1,_mm512_load_ps(C+r*32+16)));_mm512_store_si512(H+((long)(g*2+r/16)*hb+p)*512+(r%16)*32,(__m512i)_mm512_cvtne2ps_pbh(b,a));}}}
   for(long k0=0;k0<hb;k0+=KC){long kc=hb-k0<KC?hb-k0:KC;int last=k0+kc>=hb;
    for(long p=0;p<kb;p++){const u16*B=Wd+(p*hb+k0)*1024;const char*nx=(const char*)(p+1<kb?Wd+((p+1)*hb+k0)*1024:Wd+(last?0:k0+KC)*1024);
     for(int g=0;g<gs;g++){float*T=S+(p*gs+g)*1024;kern(H+((long)g*2*hb+k0)*512,H+((long)(g*2+1)*hb+k0)*512,B,kc,T,k0>0,nx+(long)g*kc*pl*64,pl);
      if(last){int e=m-g*32;if(e>32)e=32;__m512 b0=bd?_mm512_loadu_ps(bd+p*32):_mm512_setzero_ps(),b1=bd?_mm512_loadu_ps(bd+p*32+16):_mm512_setzero_ps();
       for(int r=0;r<e;r++){float*y=Y+(c+g*32+r)*d+p*32;_mm512_storeu_ps(y,_mm512_add_ps(b0,_mm512_load_ps(T+r*32)));_mm512_storeu_ps(y+16,_mm512_add_ps(b1,_mm512_load_ps(T+r*32+16)));}}}}}}
  _tile_release();}}

// x *= weight / rms(x), then the rotary turn: first half of a head with the second half
INLINE void norm_rope(float*y,long d,const float*w,const float*co,const float*si,int heads,int dh){__m512 s=_mm512_setzero_ps();for(long i=0;i<d;i+=16){__m512 v=_mm512_loadu_ps(y+i);s=_mm512_fmadd_ps(v,v,s);}
 __m512 q=_mm512_set1_ps(1.f/sqrtf(_mm512_reduce_add_ps(s)/d+1e-6f));for(long i=0;i<d;i+=16)_mm512_storeu_ps(y+i,_mm512_mul_ps(_mm512_mul_ps(_mm512_loadu_ps(y+i),q),_mm512_loadu_ps(w+i)));
 if(co){int hh=dh/2;for(int h=0;h<heads;h++)for(int i=0;i<hh;i+=16){float*a=y+h*dh+i,*b=a+hh;__m512 c=_mm512_loadu_ps(co+h*hh+i),z=_mm512_loadu_ps(si+h*hh+i),u=_mm512_loadu_ps(a),v=_mm512_loadu_ps(b);
   _mm512_storeu_ps(a,_mm512_fnmadd_ps(z,v,_mm512_mul_ps(u,c)));_mm512_storeu_ps(b,_mm512_fmadd_ps(z,u,_mm512_mul_ps(v,c)));}}}

typedef struct {const u16*q,*k,*v,*o,*g;const float*bq,*bk,*bv,*bo,*bg,*nq,*nk;} AW;
// gated multi-head attention: queries from xq (Nq x dq), keys and values from xk (Nk x dk); inner = heads*dh
void attention(const float*xq,long Nq,long dq,const float*xk,long Nk,long dk,long inner,int heads,const AW*w,const float*cq,const float*sq,const float*ck,const float*sk,float*out){
 int dh=inner/heads,hb=dh/32;long nqg=((Nq+31)/32)*2,nkb=(Nk+31)/32;int self=xq==xk&&Nq==Nk;
 u16*QP=shared(0,(size_t)nqg*16*inner*2),*KP=shared(1,(size_t)nkb*32*inner*2),*VP=shared(2,(size_t)nkb*32*inner*2),*OP=shared(3,(size_t)nqg*16*inner*2);float*GT=shared(4,(size_t)nqg*16*heads*4);
 long QS=nqg*hb*512,KS=nkb*2*hb*512,VS=nkb*(dh/16)*512;  // per head
#pragma omp parallel
 {tiles_on();
  long inm=dq>dk?dq:dk;u16*A=local(0,(size_t)(MC+32)*inm*2);float*Y=local(2,(size_t)(MC+32)*inner*4);
#pragma omp for schedule(dynamic,1)
  for(long c=0;c<Nq;c+=MC){int m=Nq-c<MC?Nq-c:MC,mg=((m+31)/32)*2;packA(xq+c*dq,dq,m,mg,dq/32,A);
   if(w->g){gemm(A,m,mg,dq/32,w->g,heads,w->bg,GT+c*heads,heads);for(long i=0;i<(long)m*heads;i+=16){__m512 v=_mm512_loadu_ps(GT+c*heads+i);_mm512_storeu_ps(GT+c*heads+i,_mm512_div_ps(_mm512_set1_ps(2.f),_mm512_add_ps(_mm512_set1_ps(1.f),vexp5(_mm512_sub_ps(_mm512_setzero_ps(),v)))));}}
   gemm(A,m,mg,dq/32,w->q,inner,w->bq,Y,inner);
   for(int t=0;t<mg*16;t++){long T=c+t;if(t<m){norm_rope(Y+t*inner,inner,w->nq,cq?cq+T*heads*dh/2:0,sq?sq+T*heads*dh/2:0,heads,dh);}
    for(int h=0;h<heads;h++)for(int k=0;k<hb;k++){u16*d=QP+h*QS+((T/16)*hb+k)*512+(T%16)*32;const float*y=Y+t*inner+h*dh+k*32;_mm512_store_si512(d,t<m?(__m512i)_mm512_cvtne2ps_pbh(_mm512_loadu_ps(y+16),_mm512_loadu_ps(y)):_mm512_setzero_si512());}}
   if(self)goto kv;continue;
   kv:;gemm(A,m,mg,dk/32,w->k,inner,w->bk,Y,inner);
   for(int t=0;t<m;t++)norm_rope(Y+t*inner,inner,w->nk,ck?ck+(c+t)*heads*dh/2:0,sk?sk+(c+t)*heads*dh/2:0,heads,dh);
   for(int g=0;g<mg;g++)for(int h=0;h<heads;h++)for(int k=0;k<hb;k++){__m512i r[16];for(int n=0;n<16;n++){int t=g*16+n;const float*y=Y+t*inner+h*dh+k*32;r[n]=t<m?(__m512i)_mm512_cvtne2ps_pbh(_mm512_loadu_ps(y+16),_mm512_loadu_ps(y)):_mm512_setzero_si512();}
     transpose16(r);long kg=c/16+g;u16*d=KP+h*KS+((kg/2)*hb+k)*1024+(kg%2)*512;for(int i=0;i<16;i++)_mm512_store_si512(d+i*32,r[i]);}
   gemm(A,m,mg,dk/32,w->v,inner,w->bv,Y,inner);
   {static const u16 ix[32] ALIGNED={0,16,1,17,2,18,3,19,4,20,5,21,6,22,7,23,8,24,9,25,10,26,11,27,12,28,13,29,14,30,15,31};__m512i ip=_mm512_load_si512(ix);
    for(int t=0;t<mg*16;t+=2)for(int h=0;h<heads;h++)for(int k=0;k<dh/16;k++){const float*y=Y+t*inner+h*dh+k*16;__m512 a=t<m?_mm512_loadu_ps(y):_mm512_setzero_ps(),b=t+1<m?_mm512_loadu_ps(y+inner):_mm512_setzero_ps();long T=c+t;
      _mm512_store_si512(VP+h*VS+((T/32)*(dh/16)+k)*512+((T%32)/2)*32,_mm512_permutexvar_epi16(ip,(__m512i)_mm512_cvtne2ps_pbh(b,a)));}}
  }
  if(!self){
#pragma omp for schedule(dynamic,1)
  for(long c=0;c<Nk;c+=MC){int m=Nk-c<MC?Nk-c:MC,mg=((m+31)/32)*2;packA(xk+c*dk,dk,m,mg,dk/32,A);
   gemm(A,m,mg,dk/32,w->k,inner,w->bk,Y,inner);
   for(int t=0;t<m;t++)norm_rope(Y+t*inner,inner,w->nk,ck?ck+(c+t)*heads*dh/2:0,sk?sk+(c+t)*heads*dh/2:0,heads,dh);
   for(int g=0;g<mg;g++)for(int h=0;h<heads;h++)for(int k=0;k<hb;k++){__m512i r[16];for(int n=0;n<16;n++){int t=g*16+n;const float*y=Y+t*inner+h*dh+k*32;r[n]=t<m?(__m512i)_mm512_cvtne2ps_pbh(_mm512_loadu_ps(y+16),_mm512_loadu_ps(y)):_mm512_setzero_si512();}
     transpose16(r);long kg=c/16+g;u16*d=KP+h*KS+((kg/2)*hb+k)*1024+(kg%2)*512;for(int i=0;i<16;i++)_mm512_store_si512(d+i*32,r[i]);}
   gemm(A,m,mg,dk/32,w->v,inner,w->bv,Y,inner);
   {static const u16 ix[32] ALIGNED={0,16,1,17,2,18,3,19,4,20,5,21,6,22,7,23,8,24,9,25,10,26,11,27,12,28,13,29,14,30,15,31};__m512i ip=_mm512_load_si512(ix);
    for(int t=0;t<mg*16;t+=2)for(int h=0;h<heads;h++)for(int k=0;k<dh/16;k++){const float*y=Y+t*inner+h*dh+k*16;__m512 a=t<m?_mm512_loadu_ps(y):_mm512_setzero_ps(),b=t+1<m?_mm512_loadu_ps(y+inner):_mm512_setzero_ps();long T=c+t;
      _mm512_store_si512(VP+h*VS+((T/32)*(dh/16)+k)*512+((T%32)/2)*32,_mm512_permutexvar_epi16(ip,(__m512i)_mm512_cvtne2ps_pbh(b,a)));}}
  }}
  // scores, soft maximum, weighted sum: QB queries against KB*32 keys at a time
  enum{QB=128,KB=32};float*S=local(3,QB*KB*32*4);u16*E=local(4,QB*KB*32*2);float O[QB/32][4][1024] ALIGNED;float mx[QB] ALIGNED,sum[QB] ALIGNED;
  long nqb=(nqg*16+QB-1)/QB;float sc=1.44269504f/sqrtf(dh);
#pragma omp for collapse(2) schedule(dynamic,1)
  for(int h=0;h<heads;h++)for(long b=0;b<nqb;b++){long q0=b*QB/16;int ng=nqg-q0<QB/16?nqg-q0:QB/16;const u16*Q=QP+h*QS+q0*hb*512;for(int i=0;i<QB;i++){mx[i]=-1e30f;sum[i]=0;}memset(O,0,sizeof O);
   for(long k0=0;k0<nkb;k0+=KB){int nk=nkb-k0<KB?nkb-k0:KB;float cm[QB] ALIGNED;for(int i=0;i<QB;i++)cm[i]=-1e30f;int tail=(k0+nk)*32>Nk?(int)((k0+nk)*32-Nk):0;
    for(int k=0;k<nk;k++){const u16*B=KP+h*KS+(k0+k)*hb*1024;const char*nx=(const char*)(B+(long)KB*hb*1024);
     for(int g=0;g<ng;g+=2){float*C=S+((long)(g/2)*KB+k)*1024;kern(Q+g*hb*512,Q+(g+1)*hb*512,B,hb,C,0,0,0);(void)nx;
      if(tail&&k==nk-1)for(int r=0;r<32;r++)for(int j=32-tail;j<32;j++)C[r*32+j]=-1e30f;
      for(int r=0;r<32;r++){__m512 v=_mm512_max_ps(_mm512_load_ps(C+r*32),_mm512_load_ps(C+r*32+16));float f=_mm512_reduce_max_ps(v);if(f>cm[g*16+r])cm[g*16+r]=f;}}}
    float re[QB];int ch=0;for(int i=0;i<ng*16;i++){float n=cm[i]>mx[i]?cm[i]:mx[i];re[i]=1;if(n!=mx[i]){if(mx[i]>-1e29f){re[i]=exp2f((mx[i]-n)*sc);ch=1;}mx[i]=n;}}
    if(ch)for(int g=0;g<ng/2;g++)for(int r=0;r<32;r++){float f=re[g*32+r];if(f!=1){sum[g*32+r]*=f;__m512 v=_mm512_set1_ps(f);for(int d=0;d<hb;d++){float*o=O[g][d]+r*32;_mm512_store_ps(o,_mm512_mul_ps(v,_mm512_load_ps(o)));_mm512_store_ps(o+16,_mm512_mul_ps(v,_mm512_load_ps(o+16)));}}}
    __m512 vs=_mm512_set1_ps(sc);
    for(int g=0;g<ng;g+=2)for(int k=0;k<nk;k++){float*C=S+((long)(g/2)*KB+k)*1024;for(int r=0;r<32;r++){__m512 m=_mm512_set1_ps(-mx[g*16+r]*sc),a=vexp3(_mm512_fmadd_ps(_mm512_load_ps(C+r*32),vs,m)),c=vexp3(_mm512_fmadd_ps(_mm512_load_ps(C+r*32+16),vs,m));
       sum[g*16+r]+=_mm512_reduce_add_ps(_mm512_add_ps(a,c));_mm512_store_si512(E+((long)(g+r/16)*KB+k)*512+(r%16)*32,(__m512i)_mm512_cvtne2ps_pbh(c,a));}}
    for(int d=0;d<hb;d++)for(int g=0;g<ng;g+=2){float*C=O[g/2][d];const u16*V=VP+h*VS+k0*(dh/16)*512+d*2*512;const u16*A0=E+(long)g*KB*512,*A1=E+(long)(g+1)*KB*512;long vs2=(dh/16)*512;
      _tile_loadd(0,C,128);_tile_loadd(1,C+512,128);_tile_loadd(2,C+16,128);_tile_loadd(3,C+528,128);
      for(int k=0;k<nk;k++){_tile_loadd(4,A0+k*512,64);_tile_loadd(6,V+k*vs2,64);_tile_dpbf16ps(0,4,6);_tile_loadd(5,A1+k*512,64);_tile_dpbf16ps(1,5,6);_tile_loadd(7,V+k*vs2+512,64);_tile_dpbf16ps(2,4,7);_tile_dpbf16ps(3,5,7);}
      _tile_stored(0,C,128);_tile_stored(1,C+512,128);_tile_stored(2,C+16,128);_tile_stored(3,C+528,128);}}
   for(int g=0;g<ng;g++)for(int r=0;r<16;r++){int t=g*16+r;long T=(q0+g)*16+r;float f=T<Nq?1.f/sum[t]:0;if(w->g&&T<Nq)f*=GT[T*heads+h];__m512 v=_mm512_set1_ps(f);
     for(int d=0;d<hb;d++){float*o=O[g/2][d]+((g%2)*16+r)*32;_mm512_store_si512(OP+((q0+g)*(long)(inner/32)+h*hb+d)*512+r*32,(__m512i)_mm512_cvtne2ps_pbh(_mm512_mul_ps(v,_mm512_load_ps(o+16)),_mm512_mul_ps(v,_mm512_load_ps(o))));}}}
#pragma omp for schedule(dynamic,1)
  for(long c=0;c<Nq;c+=MC){int m=Nq-c<MC?Nq-c:MC,mg=((m+31)/32)*2;gemm(OP+(c/16)*(inner/32)*512,m,mg,inner/32,w->o,dq,w->bo,out+c*dq,dq);}
  _tile_release();}}

// out = rmsnorm(h) * (1+scale[i]) + shift[i];  i = kind of the token (own noise level)
void norm_mod(const float*h,long N,long d,const float*scale,const float*shift,const uint8_t*kind,float*out){
#pragma omp parallel for schedule(static)
 for(long t=0;t<N;t++){const float*x=h+t*d;float*y=out+t*d;__m512 s=_mm512_setzero_ps();for(long i=0;i<d;i+=16){__m512 v=_mm512_loadu_ps(x+i);s=_mm512_fmadd_ps(v,v,s);}
  __m512 q=_mm512_set1_ps(1.f/sqrtf(_mm512_reduce_add_ps(s)/d+1e-6f)),one=_mm512_set1_ps(1.f);long k=kind?kind[t]:0;
  if(scale){const float*a=scale+k*d,*b=shift+k*d;for(long i=0;i<d;i+=16)_mm512_storeu_ps(y+i,_mm512_fmadd_ps(_mm512_mul_ps(_mm512_loadu_ps(x+i),q),_mm512_add_ps(one,_mm512_loadu_ps(a+i)),_mm512_loadu_ps(b+i)));}
  else for(long i=0;i<d;i+=16)_mm512_storeu_ps(y+i,_mm512_mul_ps(_mm512_loadu_ps(x+i),q));}}
// out = x * (1+scale[i]) + shift[i]
void mod(const float*x,long N,long d,const float*scale,const float*shift,const uint8_t*kind,float*out){
#pragma omp parallel for schedule(static)
 for(long t=0;t<N;t++){long k=kind?kind[t]:0;const float*a=scale+k*d,*b=shift+k*d;__m512 one=_mm512_set1_ps(1.f);for(long i=0;i<d;i+=16)_mm512_storeu_ps(out+t*d+i,_mm512_fmadd_ps(_mm512_loadu_ps(x+t*d+i),_mm512_add_ps(one,_mm512_loadu_ps(a+i)),_mm512_loadu_ps(b+i)));}}
// h += y * gate[i]
void add_gated(float*h,const float*y,long N,long d,const float*gate,const uint8_t*kind){
#pragma omp parallel for schedule(static)
 for(long t=0;t<N;t++){long k=kind?kind[t]:0;for(long i=0;i<d;i+=16){__m512 v=_mm512_loadu_ps(y+t*d+i),o=_mm512_loadu_ps(h+t*d+i);_mm512_storeu_ps(h+t*d+i,gate?_mm512_fmadd_ps(v,_mm512_loadu_ps(gate+k*d+i),o):_mm512_add_ps(o,v));}}}
